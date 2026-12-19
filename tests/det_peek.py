"""Deterministic replies for single messages on a fresh LOW account: python -X utf8 tests/det_peek.py "m1" "m2" ..."""
import sys, tempfile, threading
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from dalga.gateway import call
from run import Runtime, server
seed = dict(mobile_q=1000, wallet_q=500, tariff="DM-04", line_status="active", roaming_active=True, packs=[])
with tempfile.TemporaryDirectory() as tmp:
    rt = Runtime(tmp); srv = server(rt)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for m in sys.argv[1:]:
        sid = rt.store.start("qa", seed)
        code, out = call(f"http://127.0.0.1:{srv.server_port}/chat", rt.store.turn(sid, m), timeout=20)
        print(">", m, "\n<", out.get("reply", "").replace("\n", " ")[:300])
    srv.shutdown(); rt.close()
