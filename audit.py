"""Operator-only aggregate on the latest retained decisions, with no account output."""
import os
import sqlite3
import json
from pathlib import Path
from collections import Counter
from contextlib import closing
from time import time

def summary(file):
    with closing(sqlite3.connect(file.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows=db.execute("SELECT answer FROM replay WHERE ts >= ?",(time()-86400,))
        return Counter(json.loads(r[0])["event"] for r in rows)

if __name__=="__main__":
    path=Path(os.environ.get("DALGA_DATA",".runtime"))/"state.sqlite3"
    if not path.is_file():
        raise SystemExit("Start the service first.")
    print(json.dumps(summary(path),indent=2,sort_keys=True))
