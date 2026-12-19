"""python run.py starts a loopback-only, zero-install rehearsal."""
from pathlib import Path
import os
import tempfile
import threading
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, WSGIRequestHandler, make_server
from kit.service import Store, Server
from dalga.engine import Engine
from dalga.gateway import validate_base
from dalga.http import App


class Threads(ThreadingMixIn, WSGIServer):
    daemon_threads = True
    request_queue_size = 64


class Quiet(WSGIRequestHandler):
    def log_message(self,*args):
        pass


class Runtime:
    def __init__(self, directory, remote="", port=0):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.tmp.name)/"practice.db")
        self.sim=Server(self.store,port,practice=True)
        self.local=f"http://127.0.0.1:{self.sim.server_port}"
        self.thread=threading.Thread(target=self.sim.serve_forever,daemon=True)
        self.thread.start()
        self.base=validate_base(remote or self.local)
        Path(directory).mkdir(mode=0o700,parents=True,exist_ok=True)
        self.app=App(Engine(Path(directory)/"state.sqlite3"),self.base,self.local)

    def close(self):
        self.sim.shutdown()
        self.sim.server_close()
        self.thread.join()
        self.tmp.cleanup()


def server(runtime, port=0):
    return make_server("127.0.0.1",port,runtime.app,Threads,Quiet)


def main():
    hosted = os.environ.get("DALGA_HOSTED")=="1"
    url=os.getenv("HP_URL","").strip()
    if hosted and not url:
        raise SystemExit("Set HP_URL to the organizer account service.")
    port=int(os.environ.get("PORT","8080"))
    rt=Runtime(os.environ.get("DALGA_DATA",".runtime"),url,0 if hosted else int(os.getenv("PRACTICE_PORT","8765")))
    try:
        if hosted:
            from waitress import serve
            serve(rt.app,host="0.0.0.0",port=port,threads=12,max_request_body_size=3_000_000)
        else:
            print(f"Dalga | http://127.0.0.1:{port} | /chat: {'HP_URL' if url else 'local'}",flush=True)
            with server(rt,port) as srv:
                srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        rt.close()


if __name__=="__main__":
    main()
