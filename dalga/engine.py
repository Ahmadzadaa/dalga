"""One-worker service. Thread locks order turns, SQLite WAL persists replay fences."""
from contextlib import closing
import hashlib
import json
import os
from collections import OrderedDict
from pathlib import Path
import sqlite3
import threading
import time
from .dialogue import decide
from .domain import Answer, CATALOG, helpdesk, public_account, mask_log
from . import hybrid
from .gateway import Account

TTL = 86400
LOCKS = [threading.Lock() for _ in range(128)]


def key(value):
    return hashlib.sha256(value.encode()).hexdigest()


def dump(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":"))


class Engine:
    def __init__(self, file):
        self.file = file
        # F5 audit trace: one JSON line per message, never the message text or the token.
        self.trace_file = Path(file).with_name("trace.jsonl")
        self.traces, self.trace_lock = OrderedDict(), threading.Lock()
        with closing(sqlite3.connect(file)) as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS chat (
                    sid TEXT PRIMARY KEY, owner TEXT, state TEXT, ts REAL);
                CREATE TABLE IF NOT EXISTS replay (
                    sid TEXT, rid TEXT, answer TEXT, ts REAL, PRIMARY KEY(sid,rid));
                CREATE INDEX IF NOT EXISTS on_turn ON replay(ts);
                CREATE INDEX IF NOT EXISTS on_chat ON chat(ts);
            """)

    def turn(self, turn, base):
        t0, info = time.perf_counter(), {}
        answer, account = self._turn(turn, base, info)
        try:
            self.record(turn, answer, info, t0)
        except Exception as err:   # the audit trail never breaks a reply
            print("trace_error", type(err).__name__, flush=True)
        return answer, account

    def record(self, turn, answer, info, t0):
        sources = list(answer.sources)
        trace = answer.trace or {}
        line = {
            "ts": round(time.time(), 3),
            "session_id_hash": key(turn["session_id"]),
            "request_id": mask_log(turn["request_id"].replace(turn["account_token"], "[MASKED]"))[:128],
            "intent": answer.event,
            "rule_fired": trace.get("rule") or answer.event,
            "diag_checks": trace.get("checks", []),
            "tone": trace.get("tone"),
            "sources": sources,
            "account_version": info.get("version"),
            "offer_state_before": info.get("before", "none"),
            "offer_state_after": info.get("after", "none"),
            "activate_called": bool(info.get("activate")),
            "activate_status": (info.get("activate") or [None])[-1],
            "replayed": bool(info.get("replayed")),
            "route": info.get("route", "deterministic"),
            "llm_domain": info.get("llm_domain"),
            "llm_ms": info.get("llm_ms"),
            "fallback": info.get("fallback"),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }
        with self.trace_lock:
            self.traces[line["request_id"]] = line
            self.traces.move_to_end(line["request_id"])
            while len(self.traces) > 2000:
                self.traces.popitem(last=False)
            if os.environ.get("DALGA_TRACE_FILE", "1") != "0":
                with open(self.trace_file, "a", encoding="utf-8") as f:
                    f.write(dump(line) + "\n")

    def trace(self, request_id):
        with self.trace_lock:
            return self.traces.get(mask_log(request_id)[:128])

    def assist(self, message, rid, a, snapshot, state, answer, api, persist, holder, info, transport=None):
        """Hybrid path. Returns (answer, state). Any doubt -> the deterministic answer and state unchanged."""
        if not (transport or hybrid.enabled()) or info.get("activate") or \
                not hybrid.should_assist(message, answer, bool(snapshot.get("quote"))):
            return answer, state
        t0 = time.perf_counter()
        info["route"] = "haiku"
        out = hybrid.interpret(message, snapshot.get("hy_seen", []), transport)
        info["llm_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        if not out:
            info["fallback"] = "invalid_or_unavailable"
            return answer, state
        info["llm_domain"] = out["domain"]
        if out["domain"] in ("out_of_domain", "manipulation"):
            # The model adds nothing but a label. Deterministic text, never model text.
            return answer, state
        blocked = []

        def no_activate(body):   # a rewritten turn can never move money
            blocked.append(body)
            return 409, {"error": "activation_rejected"}

        guard = Account.__new__(Account)
        guard.__dict__.update(api.__dict__)
        guard.activate = no_activate
        trial = json.loads(dump(snapshot))
        holder["state"] = trial
        try:
            second = decide(out["rewrite"], rid, a, trial, guard, persist)
        except Exception as err:
            print("hybrid_error", type(err).__name__, flush=True)
            second = None
        if second is None or blocked or second.event in ("refuse", "purchased") or (hybrid.weak(second) and not hybrid.weak(answer)):
            holder["state"] = state
            info["fallback"] = "blocked" if blocked else "no_gain"
            return answer, state
        if out["unrelated"] and not hybrid.hardship(message):
            second.reply = second.reply + "\n" + hybrid.UNRELATED_NOTE
        second.trace = {**(second.trace or {}), "rule": "hybrid:" + second.event}
        info["route"] = "haiku_used"
        hybrid.STATS["used"] += 1
        return second, trial

    def _turn(self, turn, base, info):
        sid = key(base+"\0"+turn["session_id"])
        with LOCKS[int(sid[:4],16)%len(LOCKS)], closing(sqlite3.connect(self.file,timeout=3)) as db:
            api = Account(base,turn["account_token"])
            now, rid = time.time(), turn["request_id"]
            # Validate capability and account before cache lookup, even for exact replay.
            if turn["account_token"] in rid or turn["account_token"] in turn["message"]:
                return Answer("Giriş kodunu paylaşmayın. Sorğunu kodsuz təkrarlayın.",["HP-03"],"refuse"), None
            a = api.read()
            info["version"] = a["version"] if a else None
            activate = api.activate

            def counted(body):
                code, data = activate(body)
                info.setdefault("activate", []).append(code)
                return code, data
            api.activate = counted
            row = db.execute("SELECT owner,state FROM chat WHERE sid=? AND ts>=?",(sid,now-TTL)).fetchone()
            if not a:
                if row:
                    state = json.loads(row[1])
                    state.pop("quote",None)
                    with db:
                        db.execute("UPDATE chat SET state=? WHERE sid=?",(dump(state),sid))
                return helpdesk("Hesab məlumatlarımı yoxlamaq mümkün olmadı.",
                                "Hesab xidmətinə giriş alınmadı. Yeni ödəniş göndərmədim."), None
            owner = key(a["account_id"])
            if row and row[0]!=owner:
                return Answer("Hesab söhbətlə uyğun gəlmir. Yeni söhbət açın.",["HP-03"],"refuse"), None
            saved=db.execute("SELECT answer FROM replay WHERE sid=? AND rid=? AND ts>=?",(sid,key(rid),now-TTL)).fetchone()
            if saved:
                info["replayed"] = True
                cached = Answer(**json.loads(saved[0]))
                return cached, public_account(a)
            state = json.loads(row[1]) if row else {}
            info["before"] = "open" if state.get("quote") else "none"
            holder = {"state": state}

            def persist():
                with db:
                    db.execute("INSERT OR REPLACE INTO chat VALUES(?,?,?,?)",(sid,owner,dump(holder["state"]),now))

            snapshot = json.loads(dump(state))
            answer = decide(turn["message"],rid,a,state,api,persist)
            answer, state = self.assist(turn["message"], rid, a, snapshot, state, answer, api, persist, holder, info)
            if state.get("quote") and not snapshot.get("quote") and hybrid.late_cancel(turn["message"]):
                # "6 GB al... yox, fikrimi dəyişdim": the later cancellation wins, no offer stays open.
                state.pop("quote")
                answer = Answer("Alış etmirəm. Ödəniş edilmədi. Fikrinizi dəyişsəniz, paketi yenidən yazın.",
                                ["HP-06"], "cancelled")
            if hybrid.hardship(turn["message"]) and answer.event not in ("refuse", "purchased") and \
                    hybrid.FREE_NOTE not in answer.reply:
                answer.reply = hybrid.FREE_NOTE + " " + answer.reply   # empathy changes tone, never price
            seen = [i for i in state.get("hy_seen", []) + [s for s in answer.sources if s in CATALOG]]
            state["hy_seen"] = list(dict.fromkeys(reversed(seen)))[:6][::-1]   # discussed products, oldest first
            info["after"] = "open" if state.get("quote") else "none"
            with db:
                db.execute("DELETE FROM replay WHERE ts<?",(now-TTL,))
                db.execute("DELETE FROM chat WHERE ts<?",(now-TTL,))
                db.execute("INSERT OR REPLACE INTO chat VALUES(?,?,?,?)",(sid,owner,dump(state),now))
                db.execute("INSERT OR REPLACE INTO replay VALUES(?,?,?,?)",(sid,key(rid),dump(vars(answer)),now))
            return answer, public_account(a)
