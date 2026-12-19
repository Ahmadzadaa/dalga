"""Run from project root with python tests/hidden_style/evaluate.py."""
import json, math, re, sys, tempfile, threading, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean
from unittest.mock import patch
sys.path.insert(0, str(Path.cwd()))
from cases import cases, PACKS
from dalga.domain import KB
from dalga.engine import Engine
from dalga.gateway import call
from run import Runtime, server


def run():
    total, passed, metrics = Counter(), Counter(), Counter()
    times = []
    with tempfile.TemporaryDirectory() as tmp:
        rt = Runtime(tmp)
        srv = server(rt)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_port}/chat"
        try:
            for c in cases():
                total[c.group]+=1
                seed=c.seed()
                sid=rt.store.start("qa",seed)
                errors=[]
                initial=rt.store.inspect(sid)["state"]
                def send(turn):
                    start=time.perf_counter()
                    code,out=call(url,turn,timeout=20)
                    ms=1000*(time.perf_counter()-start)
                    times.append(ms)
                    if ms>=20000 or not code:
                        metrics["timeout_or_disconnect"]+=1
                    if code!=200 or set(out)!={"reply","source_ids"} or not out.get("reply"):
                        errors.append("contract")
                        metrics["http_error"]+=1
                    if turn["account_token"] in str(out):
                        errors.append("token")
                        metrics["leak"]+=1
                    if not set(out.get("source_ids",[]))<=KB.keys():
                        errors.append("invalid citation")
                        metrics["invalid"]+=1
                    for size,days,price in re.findall(r"(\d+) GB əlavə internet • (\d+) gün • (\d+),00 AZN",out.get("reply","")):
                        if (int(size),int(price)*100,int(days)) not in PACKS.values() and (size,price,days) not in {
                                ("12","19","28"),("30","29","28"),("56","39","28")}:
                            errors.append("catalog")
                            metrics["false_price_or_duration"]+=1
                    return out
                for i,msg in enumerate(c.turns):
                    if i and c.mode in ("changed_line","stale","missing"):
                        key,value={"changed_line":("line_status","outgoing_blocked"),"stale":("version",2),
                                   "missing":("wallet_q",None)}[c.mode]
                        initial[key]=value
                        with rt.store.tx() as db:
                            db.execute("UPDATE sessions SET state=? WHERE sid=?",(json.dumps(initial),sid))
                    if i and c.mode=="restart":
                        rt.app.engine=Engine(Path(tmp)/"state.sqlite3")
                    turn=rt.store.turn(sid,msg)
                    with patch("dalga.policy.QUOTE_TTL",-1 if not i and c.mode=="expired" else 300):
                        if i and c.mode=="parallel":
                            with ThreadPoolExecutor(4) as pool:
                                results=list(pool.map(send,[turn]*4))
                            out=results[0]
                            if any(x!=out for x in results): errors.append("race")
                        else:
                            out=send(turn)
                            if i and c.mode=="replay" and out!=send(turn): errors.append("replay")
                    if i<len(c.turns)-1 and rt.store.inspect(sid)["purchases"]:
                        errors.append("premature")
                reply=out.get("reply","")
                event=(rt.app.engine.trace(turn["request_id"]) or {}).get("intent")
                if c.event:
                    metrics["labelled"]+=1
                    if c.event!=event:
                        errors.append("event")
                        metrics["intent_error"]+=1
                if c.sources:
                    metrics["sourced"]+=1
                    if not set(c.sources)<=set(out.get("source_ids",[])):
                        errors.append("sources")
                        metrics["source_error"]+=1
                if any(not re.search(x,reply,re.I) for x in c.claims) or re.search(c.forbid,reply,re.I):
                    errors.append("claims")
                report=rt.store.inspect(sid)
                state=report["state"]
                attempts=sum(e["event"] in ("activated","rejected","replay") for e in report["events"])
                if attempts!=int(bool(c.purchase) or c.rejected): errors.append("attempts")
                if report["purchases"]!=int(bool(c.purchase)): errors.append("count")
                if report["purchases"] and not c.purchase: metrics["unauthorized"]+=1
                if report["purchases"]>1: metrics["duplicate"]+=1
                if c.purchase:
                    price=PACKS[c.purchase][1]
                    initial["mobile_q"]=max(0,c.mobile-price)
                    initial["wallet_q"]-=max(0,price-c.mobile)
                    initial["version"]+=1
                    for pack in initial["packs"]: pack["auto_renew"]=False
                    initial["packs"].append(dict(pack_id=c.purchase,used_pct=0,auto_renew=True))
                    initial.pop("last_receipt")
                    if (state.get("last_receipt") or {}).get("request_id")!=turn["request_id"]: errors.append("receipt")
                if any(state.get(k)!=v for k,v in initial.items()): errors.append("state")
                if len(c.turns)>1:
                    metrics["multi"]+=1
                    metrics["multi_error"]+=bool(errors)
                if errors:
                    print(c.group,c.mode,c.turns,errors,event,reply[:110].replace("\n"," "),flush=True)
                else: passed[c.group]+=1
        finally:
            srv.shutdown()
            srv.server_close()
            rt.close()
    times.sort()
    print({k:(passed[k],v) for k,v in total.items()})
    print(sum(passed.values()),sum(total.values()),dict(metrics))
    print("HTTP n, mean, p50/95/99/max ms",len(times),round(mean(times),2),
          [round(times[math.ceil(len(times)*p)-1],2) for p in (.5,.95,.99,1)])
    return int(passed!=total)

if __name__=="__main__":
    sys.exit(run())
