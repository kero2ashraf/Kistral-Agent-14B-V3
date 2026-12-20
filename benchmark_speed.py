#!/usr/bin/env python3
"""Paired local timing comparison; no fabricated model outputs or accuracy claims."""
import argparse
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path
from datetime import datetime
from chat_core import chat_turn, model_status
from file_context import DocumentCache
from live_chat_test import CASES, PREFERENCES

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repeats",type=int,default=2)
    p.add_argument("--output",type=Path,default=Path("speed_results"))
    args=p.parse_args()
    if not 1<=args.repeats<=10:p.error("repeats must be 1–10")
    state,model=model_status()
    if state!="ready":raise SystemExit(f"Ollama {state}; launch Ollama and install {model}.")
    print("Warming local model (excluded from measurements)…",flush=True)
    chat_turn("What is machine learning?",speed_mode="legacy")
    rows=[]
    for repeat in range(args.repeats):
        modes=("legacy","auto") if repeat%2==0 else ("auto","legacy")
        for mode in modes:
            histories=defaultdict(list)
            for name,session,prompt,check,rubric in CASES:
                prev=histories[session]
                t=time.monotonic()
                try:
                    r=chat_turn(prompt,prev,speed_mode=mode,language_preference=PREFERENCES.get(name,"auto"))
                    elapsed=round(time.monotonic()-t,3)
                    status=("REVIEW" if r["answer"] is not None else "FAIL") if check is None else ("PASS" if check(r) else "FAIL")
                    if r["answer"] is not None:
                        from chat_core import answer_text
                        prev.extend([{"role":"user","content":prompt},{"role":"assistant","content":answer_text(r["answer"])}])
                    row={"repeat":repeat,"mode":mode,"case":name,"status":status,"seconds":elapsed,"requests":r["requests"],"attempted_requests":r.get("attempted_requests"),"output_tokens":r["output_tokens"],"answer":r["answer"],"rubric":rubric}
                except Exception as exc:
                    row={"repeat":repeat,"mode":mode,"case":name,"status":"ERROR","seconds":round(time.monotonic()-t,3),"error":str(exc)}
                rows.append(row);print(mode,name,row["status"],row["seconds"],flush=True)
    # A distinct synthetic text file tests first extraction vs identical cached bytes.
    cache=DocumentCache();data=("Unrelated text. "*900+"\nThe test document project label is Blue-Orchid.").encode()
    files=[]
    for i in range(2):
        t=time.monotonic();doc,hit=cache.get("speed_fixture.txt",data);prep=time.monotonic()-t
        try:
            r=chat_turn("What is the project label in the document?",document=doc)
            files.append({"cache_hit":hit,"prepare_seconds":prep,"answer_seconds":r["seconds"],"answer":r["answer"],"contains_expected_label":"Blue-Orchid" in str(r["answer"]),"coverage":r["document"]})
        except Exception as exc:files.append({"cache_hit":hit,"prepare_seconds":prep,"error":str(exc)})
    summary={}
    for mode in ("legacy","auto"):
        subset=[r for r in rows if r["mode"]==mode]
        good=[r for r in subset if r["status"]!="ERROR"]
        summary[mode]={"cases":len(subset),"counts":{x:sum(r["status"]==x for r in subset) for x in ("PASS","FAIL","ERROR","REVIEW")},"median_seconds_non_error":statistics.median(r["seconds"] for r in good) if good else None,"requests_non_error":sum(r["requests"] for r in good)}
    out=args.output/datetime.now().strftime("%Y%m%d-%H%M%S");out.mkdir(parents=True)
    result={"model":model,"repeats":args.repeats,"warm_model":True,"summary":summary,"rows":rows,"document_cache":files,"note":"REVIEW cases require manual quality assessment. Latency only reflects this hardware and run; errors are counted separately."}
    (out/"comparison.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2));print("Saved",out/"comparison.json")
if __name__=="__main__":main()
