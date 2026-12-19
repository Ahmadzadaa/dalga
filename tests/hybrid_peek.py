"""Show what the model layer returns for a message: python -X utf8 tests/hybrid_peek.py "msg" [NET-09,NET-01]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from dalga import hybrid
msgs = [sys.argv[1]] if len(sys.argv) > 1 else []
ctx = sys.argv[2].split(",") if len(sys.argv) > 2 else []
for m in msgs:
    print(hybrid.interpret(m, ctx), hybrid.STATS["ms"])
