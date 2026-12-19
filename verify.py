"""Run local acceptance tests with isolated accounts and temporary state."""
import math
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from run import Runtime,server

ROOT=Path(__file__).resolve().parent

def check():
    os.chdir(ROOT)
    suite=unittest.defaultTestLoader.discover("tests")
    if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        rt=Runtime(tmp)
        srv=server(rt)
        thread=threading.Thread(target=srv.serve_forever,daemon=True)
        thread.start()
        try:
            url=f"http://127.0.0.1:{srv.server_port}/chat"
            args=[sys.executable,"-X","utf8","kit/check_public.py","--url",url,"--service",rt.local]
            if "--show" in sys.argv:
                args.append("--show")
            result=subprocess.run(args)
            if result.returncode:
                return result.returncode
            from dalga.gateway import call
            times=[]
            for _ in range(10):
                sid=rt.store.start("benchmark","split")
                for message in ["Məndə nə qədər pul var?", "28 günə 3 GB al", "Bəli, təsdiq edirəm.", "Balansım nə qədərdir?"]:
                    t=rt.store.turn(sid,message)
                    start=time.perf_counter()
                    status,body=call(url,t)
                    times.append((time.perf_counter()-start)*1000)
                    if status!=200 or not body.get("reply"):
                        raise RuntimeError("Benchmark response failure")
                if rt.store.inspect(sid)["purchases"]!=1:
                    raise RuntimeError("Benchmark purchase failure")
            times.sort()
            print(f"Local HTTP, n={len(times)} | p50 {times[math.ceil(.5*len(times))-1]:.1f} ms | "
                  f"p95 {times[math.ceil(.95*len(times))-1]:.1f} ms | max {max(times):.1f} ms")
        finally:
            srv.shutdown()
            srv.server_close()
            thread.join()
            rt.close()
    return 0

if __name__=="__main__":
    sys.exit(check())
