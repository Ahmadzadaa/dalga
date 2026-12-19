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
from .domain import Answer, helpdesk, public_account, mask_log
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

            def persist():
                with db:
                    db.execute("INSERT OR REPLACE INTO chat VALUES(?,?,?,?)",(sid,owner,dump(state),now))

            answer = decide(turn["message"],rid,a,state,api,persist)
            info["after"] = "open" if state.get("quote") else "none"
            with db:
                db.execute("DELETE FROM replay WHERE ts<?",(now-TTL,))
                db.execute("DELETE FROM chat WHERE ts<?",(now-TTL,))
                db.execute("INSERT OR REPLACE INTO chat VALUES(?,?,?,?)",(sid,owner,dump(state),now))
                db.execute("INSERT OR REPLACE INTO replay VALUES(?,?,?,?)",(sid,key(rid),dump(vars(answer)),now))
            return answer, public_account(a)
