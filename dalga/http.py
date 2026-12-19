"""Small WSGI adapter. The practice UI has a separate loopback simulator."""
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
from .domain import KB, ROOT, catalog, helpdesk, public_account
from .engine import dump
from .gateway import Account, call
from . import voice

FIXTURES = set(json.loads((ROOT/"kit/accounts.json").read_text(encoding="utf-8")))
PUBLIC = {"/": ("index.html","text/html"), "/ui.js": ("ui.js","text/javascript"),
          "/style.css":("style.css","text/css")}
LOCKS = [threading.Lock() for _ in range(128)]
HOSTED = os.environ.get("DALGA_HOSTED")=="1"
# Only the hosted demo UI is limited (local rehearsals and audits are not). /chat, the evaluator's
# contract, is never throttled.
DEMO_LIMITS = {"start": (20, 600), "turn": (40, 60), "tts": (30, 300), "stt": (20, 300)}   # (requests, seconds) per client
DEMO_MAX = 300   # characters per demo UI message; /chat keeps its own contract limit


FIELDS = ("session_id","request_id","message","account_token")


def valid(d):
    # The four contract fields are required. Anything extra the evaluator adds is ignored, not refused.
    if not all(isinstance(d.get(k),str) for k in FIELDS):
        return False
    s = {k: d[k] for k in FIELDS}
    return bool(all(s[k].strip() for k in ("session_id","request_id","account_token")) and
                len(s["message"])<=8000 and len(s["session_id"])<=512 and len(s["request_id"])<=512 and
                re.fullmatch(r"[!-~]{1,4096}",s["account_token"]) and
                all(not any(0xd800<=ord(c)<=0xdfff for c in v) for v in s.values()))


def fallback():
    """A valid /chat request always gets HTTP 200 JSON, even when this server fails internally."""
    return helpdesk("Sorğum emal olunmadı. Hesabımı və son əməliyyatı yoxlamağınızı xahiş edirəm.",
                    "Texniki xəta baş verdi. Heç bir ödənişi təkrar göndərmirəm.").public()


class App:
    def __init__(self, engine, base, local):
        self.engine, self.base, self.local = engine, base, local
        self.handles = {}
        self.lock = threading.Lock()
        self.hits = {}

    def allowed(self, client, kind):
        """Sliding window per client. Returns False once the demo limit is reached."""
        cap, window = DEMO_LIMITS[kind]
        now = time.time()
        with self.lock:
            if len(self.hits) > 5000:
                self.hits = {k: v for k, v in self.hits.items() if v and v[-1] > now - 600}
            recent = [t for t in self.hits.get((client, kind), []) if t > now - window]
            if len(recent) >= cap:
                self.hits[(client, kind)] = recent
                return False
            recent.append(now)
            self.hits[(client, kind)] = recent
            return True

    def practice(self, d):
        # Handles are random per tab, short-lived and valid ONLY on the local simulator.
        handle = d.get("handle","")
        msg = d.get("message","")
        if not isinstance(handle,str) or not isinstance(msg,str) or len(msg)>DEMO_MAX:
            return {"error":"input"}
        if not handle:
            fixture = d.get("fixture","split")
            if not isinstance(fixture,str) or fixture not in FIXTURES:
                return {"error":"fixture"}
            code, turn = call(self.local+"/practice/turn", {"fixture":fixture,"message":"Hesabın icmalı"})
            if code!=200 or not valid(turn): return {"error":"start"}
            account = Account(self.local,turn["account_token"]).read()
            if not account: return {"error":"account"}
            handle = secrets.token_urlsafe(24)
            with self.lock:
                self.handles={k:v for k,v in self.handles.items() if v[1]>time.time()}
                if len(self.handles)>1500: return {"error":"limit"}
                self.handles[handle]=(turn["session_id"],time.time()+3600)
            return {"handle":handle,"account":public_account(account)}
        with LOCKS[hash(handle)%len(LOCKS)]:
            sid, expiry = self.handles.get(handle,(None,0))
            if not sid or time.time()>expiry or not msg.strip(): return {"error":"expired"}
            code, turn = call(self.local+"/practice/turn",{"session_id":sid,"message":msg})
            if code!=200 or not valid(turn): return {"error":"turn"}
            answer, account = self.engine.turn(turn,self.local)
            return {**answer.public(),"account":account,"event":answer.event,"card":answer.card,
                    "trace_id":turn["request_id"],
                    "evidence":[{"id":i,"title":KB[i]["title"],"text":KB[i]["text"]} for i in answer.sources]}

    def trace(self, env, request_id):
        """F5 "Niyə bu cavab?": the internal audit line for one reply. Not part of /chat.
        Hosted: same-origin browser requests only, no key; the line never holds a message, token or secret."""
        if HOSTED and env.get("HTTP_SEC_FETCH_SITE") != "same-origin":
            return "403 Forbidden","application/json",b'{"error":"forbidden"}'
        line = self.engine.trace(urllib.parse.unquote(request_id)) if 0 < len(request_id) <= 512 else None
        if not line:
            return "404 Not Found","application/json",b'{"error":"not_found"}'
        return {**line, "sources": [{"id": i, "title": KB[i]["title"], "text": KB[i]["text"]}
                                    for i in line["sources"] if i in KB]}

    def client(self, env):
        # Behind a hosting proxy the client address arrives in X-Forwarded-For.
        fwd = env.get("HTTP_X_FORWARDED_FOR","") if HOSTED else ""
        return (fwd.split(",")[0].strip() or env.get("REMOTE_ADDR",""))[:64]

    def speak(self, env):
        """Demo UI "Dinlə": one reply read aloud by ElevenLabs. Never part of /chat; the key stays on the server."""
        if HOSTED and env.get("HTTP_SEC_FETCH_SITE") != "same-origin":
            return "403 Forbidden","application/json",b'{"error":"forbidden"}'
        length = int(env.get("CONTENT_LENGTH") or "0")
        if not (0<length<=8192):
            raise ValueError()
        d = json.loads(env["wsgi.input"].read(length).decode("utf-8-sig"))
        if not (isinstance(d,dict) and isinstance(d.get("text"),str) and isinstance(d.get("voice"),str)
                and 0<len(d["text"].strip())<=1200):
            raise ValueError()
        if HOSTED and not self.allowed(self.client(env), "tts"):
            return "429 Too Many Requests","application/json",b'{"error":"busy"}'
        audio = voice.speak(d["text"], d["voice"])
        if not audio:
            return "424 Failed Dependency","application/json",b'{"error":"tts_unavailable"}'
        return "200 OK","audio/mpeg",audio

    def listen(self, env):
        """Demo UI voice input: browser audio -> ElevenLabs Scribe -> text for the message box.
        The text is only put in the box; the person sends it. Never part of /chat; audio is not kept."""
        if HOSTED and env.get("HTTP_SEC_FETCH_SITE") != "same-origin":
            return "403 Forbidden","application/json",b'{"error":"forbidden"}'
        length = int(env.get("CONTENT_LENGTH") or "0")
        if not (0<length<=voice.MAX_AUDIO):
            raise ValueError()
        if HOSTED and not self.allowed(self.client(env), "stt"):
            return "429 Too Many Requests","application/json",b'{"error":"busy"}'
        text = voice.transcribe(env["wsgi.input"].read(length), env.get("CONTENT_TYPE",""))
        if not text:
            return "424 Failed Dependency","application/json",b'{"error":"stt_unavailable"}'
        return {"text": text}

    def route(self, env):
        path, method = env["PATH_INFO"], env["REQUEST_METHOD"]
        if method=="GET" and path in PUBLIC:
            name, mime = PUBLIC[path]
            return "200 OK",mime,(ROOT/"web"/name).read_bytes()
        if method=="GET" and path=="/health":
            return {"status":"ok","sections":len(KB)}
        if method=="GET" and path=="/catalog":
            return catalog()
        if method=="GET" and path.startswith("/ui/trace/"):
            return self.trace(env, path[len("/ui/trace/"):])
        if method=="GET" and path=="/ui/tts":
            return voice.config()
        if method=="POST" and path=="/ui/tts":
            return self.speak(env)
        if method=="POST" and path=="/ui/stt":
            return self.listen(env)
        if method!="POST" or path not in ("/chat","/demo"):
            return "404 Not Found","text/plain",b"Not found"
        # Content-Type is not required: the body is parsed as JSON whatever the header says.
        length = int(env.get("CONTENT_LENGTH") or "0")
        if not (0<length<=65536):
            raise ValueError()
        d = json.loads(env["wsgi.input"].read(length).decode("utf-8-sig"))
        if not isinstance(d,dict): raise ValueError()
        if path=="/demo":
            if HOSTED and not self.allowed(self.client(env), "turn" if d.get("handle") else "start"):
                return "429 Too Many Requests","application/json",b'{"error":"busy"}'
            return self.practice(d)
        if not valid(d): raise ValueError()
        try:
            answer, _ = self.engine.turn({k: d[k] for k in FIELDS},self.base)
        except Exception as err:
            print("chat_error",type(err).__name__,flush=True)
            return fallback()
        return answer.public()

    def __call__(self,env,start):
        try:
            res = self.route(env)
            if isinstance(res,dict):
                code,mime,body = "200 OK","application/json",dump(res).encode()
            else:
                code,mime,body=res
        except (ValueError,OverflowError,RecursionError):
            code,mime,body = "400 Bad Request","application/json",b'{"error":"invalid_request"}'
        except Exception as err:
            # Never log a request, its token, a response, or upstream exception details. Never answer 5xx:
            # /chat gets the 200 support fallback, anything else a 400.
            print("application_error",type(err).__name__,flush=True)
            if env.get("PATH_INFO","")=="/chat" and env.get("REQUEST_METHOD")=="POST":
                code,mime,body = "200 OK","application/json",dump(fallback()).encode()
            else:
                code,mime,body = "400 Bad Request","application/json",b'{"error":"invalid_request"}'
        start(code,[("Content-Type",mime if mime.startswith("audio/") else mime+"; charset=utf-8"),("Content-Length",str(len(body))),
                    ("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),
                    ("Content-Security-Policy","default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; media-src 'self' blob:"),
                    ("Referrer-Policy","no-referrer"),("Permissions-Policy","camera=(), microphone=(self), geolocation=()"),
                    *([("Strict-Transport-Security","max-age=31536000")] if HOSTED else [])])
        return [body]
