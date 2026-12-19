"""One-worker service. Thread locks order turns, SQLite WAL persists replay fences."""
from contextlib import closing
import hashlib
import json
import sqlite3
import threading
import time
from .dialogue import decide
from .domain import Answer, helpdesk, public_account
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
        sid = key(base+"\0"+turn["session_id"])
        with LOCKS[int(sid[:4],16)%len(LOCKS)], closing(sqlite3.connect(self.file,timeout=3)) as db:
            api = Account(base,turn["account_token"])
            now, rid = time.time(), turn["request_id"]
            # Validate capability and account before cache lookup, even for exact replay.
            a = api.read()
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
                cached = Answer(**json.loads(saved[0]))
                return cached, public_account(a)
            state = json.loads(row[1]) if row else {}

            def persist():
                with db:
                    db.execute("INSERT OR REPLACE INTO chat VALUES(?,?,?,?)",(sid,owner,dump(state),now))

            answer = decide(turn["message"],rid,a,state,api,persist)
            with db:
                db.execute("DELETE FROM replay WHERE ts<?",(now-TTL,))
                db.execute("DELETE FROM chat WHERE ts<?",(now-TTL,))
                db.execute("INSERT OR REPLACE INTO chat VALUES(?,?,?,?)",(sid,owner,dump(state),now))
                db.execute("INSERT OR REPLACE INTO replay VALUES(?,?,?,?)",(sid,key(rid),dump(vars(answer)),now))
            return answer, public_account(a)
