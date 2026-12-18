#!/usr/bin/env python3
"""GSM8K external evaluation: same model, Direct vs Kistral V3, strict numeric exact match."""
import argparse, csv, hashlib, json, pathlib, platform, random, re, statistics, subprocess, time, urllib.request
from decimal import Decimal, InvalidOperation
import kistral as v3
import kistral_v1 as v1

SOURCE = "https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl"
DATA_SHA256 = "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14"
SIZE = 1319
SEED = 42
MODES = {"direct":"Direct", "v2":"Kistral V2", "v3":"Kistral V3"}
NUMBER = re.compile(r"^[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$")
def numeric(value):
    if type(value) not in (str,int,float): return None
    s=str(value).strip()
    if not NUMBER.fullmatch(s): return None
    try:
        n=Decimal(s.replace(",",""))
        return n if n.is_finite() else None
    except InvalidOperation: return None

def expected(answer):
    if not isinstance(answer,str) or "####" not in answer: raise ValueError("reference missing ####")
    val=numeric(answer.rsplit("####",1)[1])
    if val is None: raise ValueError("invalid reference number")
    return val

def load_data(path):
    source_path=pathlib.Path(path)
    if not source_path.exists():
        print("Downloading official GSM8K test split...",flush=True)
        with urllib.request.urlopen(SOURCE,timeout=90) as response:
            raw=response.read(10_000_000)
        source_path.parent.mkdir(parents=True,exist_ok=True)
        source_path.write_bytes(raw)
    raw=source_path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=DATA_SHA256: raise ValueError("Dataset SHA-256 mismatch. Use the verified official GSM8K test.jsonl byte-for-byte.")
    rows=[json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    if len(rows)!=SIZE: raise ValueError(f"Expected {SIZE} official test rows, got {len(rows)}")
    for item in rows:
        if not isinstance(item.get("question"),str) or not item["question"].strip(): raise ValueError("invalid question")
        expected(item["answer"])
    return rows,digest

def selection(n):
    if not 1<=n<=SIZE: raise ValueError("sample size outside test set")
    return random.Random(SEED).sample(range(SIZE),n) if n<SIZE else list(range(SIZE))

def prompt(question):
    return question+"\nReturn only the final numeric answer, without units, explanation, or markdown."

def execute(q,mode):
    p=prompt(q)
    if mode=="direct": return v1.run(p,"Direct")
    if mode=="v2": return v3.v2.run(p)
    if mode=="v3": return v3.run(p)
    raise ValueError("invalid mode")

def score(answer,reference):
    pred=numeric(answer)
    return pred is not None and pred==reference

def summarize(rows,modes):
    result={}
    for m in modes:
        r=[x for x in rows if x["mode"]==m]
        if not r:continue
        result[m]={"correct":sum(x["correct"] for x in r),"n":len(r),
          "accuracy_pct":100*statistics.mean(x["correct"] for x in r),
          "median_seconds":statistics.median(x["seconds"] for x in r),
          "mean_input_tokens":statistics.mean(x["input_tokens"] for x in r),
          "mean_output_tokens":statistics.mean(x["output_tokens"] for x in r),
          "requests":sum(x["requests"] for x in r),"tool_calls":sum(x["tool_calls"] for x in r)}
    return result

def chart(summary,folder):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipping chart");return
    colors={"direct":"#8fa4b8","v2":"#a294df","v3":"#55d6ae"}
    modes=list(summary)
    fig,ax=plt.subplots(figsize=(10,6),facecolor="#101623");ax.set_facecolor("#101623")
    vals=[summary[m]["accuracy_pct"] for m in modes]
    bars=ax.bar([MODES[m] for m in modes],vals,width=.5,color=[colors[m] for m in modes])
    ax.bar_label(bars,labels=[f"{summary[m]['correct']}/{summary[m]['n']} ({summary[m]['accuracy_pct']:.1f}%)" for m in modes],padding=6,color="white",fontsize=13)
    ax.set_ylim(0,115);ax.tick_params(colors="white");ax.grid(axis="y",alpha=.12);ax.set_axisbelow(True)
    for s in ax.spines.values():s.set_visible(False)
    ax.set_ylabel("Numeric exact match (%)",color="white")
    fig.text(.08,.95,"KISTRAL-14B | GSM8K EXTERNAL EVALUATION",color="white",weight="bold",fontsize=16)
    fig.text(.08,.90,f"Official test split · {summary[modes[0]]['n']} tasks per configuration · zero-shot answer-only",color="#acbbcc",fontsize=11)
    fig.text(.08,.04,"Custom evaluation harness; same base model. Not an official leaderboard score.",color="#acbbcc",fontsize=9)
    fig.subplots_adjust(top=.84,bottom=.15);fig.savefig(folder/"GSM8K_Benchmark.png",dpi=180);plt.close(fig)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit",type=int,default=50)
    ap.add_argument("--full",action="store_true",help="All 1319 test rows; considerably slower")
    ap.add_argument("--dataset",default="data/gsm8k_test.jsonl")
    ap.add_argument("--modes",default="direct,v3",help="Comma-separated direct,v2,v3")
    args=ap.parse_args()
    modes=args.modes.split(",")
    if not modes or len(set(modes))!=len(modes) or any(m not in MODES for m in modes):ap.error("invalid modes")
    idx=selection(SIZE if args.full else args.limit)
    data,digest=load_data(args.dataset)
    folder=pathlib.Path("external_results")/time.strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True,exist_ok=False)
    try:
        info=subprocess.run(["ollama","show",v1.BASE],capture_output=True,text=True,timeout=30)
        (folder/"model_info.txt").write_text(info.stdout+info.stderr)
        tags=json.load(urllib.request.urlopen("http://127.0.0.1:11434/api/tags",timeout=10))
        matching=[m for m in tags.get("models",[]) if m.get("name")==v1.BASE or m.get("model")==v1.BASE]
    except Exception:
        matching=[]
    meta={"dataset":"GSM8K official test split","source_url":SOURCE,"dataset_sha256":digest,"dataset_rows":SIZE,"sample_seed":SEED,"selected_indices":idx,"model":v1.BASE,"ollama_model_metadata":matching,"platform":platform.platform(),"python":platform.python_version(),"modes":modes,"temperature":0,"context":4096,"seed":42,"prompt_protocol":"Zero-shot, answer-only; identical user question; strict numeric exact match","complete":False}
    def save_meta():(folder/"metadata.json").write_text(json.dumps(meta,indent=2))
    save_meta()
    print(f"Sample: {len(idx)} questions x {len(modes)} modes; dataset SHA256 {digest}",flush=True)
    print("Warming model...",flush=True)
    v1.request([{"role":"user","content":"Return a JSON object with ready=true."}],32)
    out=[]
    for i,index in enumerate(idx):
        item=data[index];ref=expected(item["answer"])
        # Alternate order to limit systematic position bias.
        order=modes[i%len(modes):]+modes[:i%len(modes)]
        for mode in order:
            res=execute(item["question"],mode);ok=score(res["answer"],ref)
            row={"index":index,"mode":mode,"correct":int(ok),"expected":str(ref),"answer":json.dumps(res["answer"]),"seconds":res["seconds"],"input_tokens":res["input_tokens"],"output_tokens":res["output_tokens"],"requests":res["requests"],"tool_calls":res["tool_calls"]}
            out.append(row)
            with (folder/"traces.jsonl").open("a") as f:f.write(json.dumps({"index":index,"mode":mode,"question":item["question"],"expected":str(ref),"correct":ok,**res})+"\n")
            with (folder/"benchmark.csv").open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerows(out)
            print(f"{i+1:4}/{len(idx)} | row {index:4} | {mode:6} | {'PASS' if ok else 'FAIL'} | {res['seconds']:.3f}s",flush=True)
    summary=summarize(out,modes)
    if any(summary[m]["n"]!=len(idx) for m in modes):raise RuntimeError("incomplete evaluation")
    (folder/"summary.json").write_text(json.dumps(summary,indent=2))
    meta["complete"]=True;save_meta()
    chart(summary,folder)
    print(json.dumps(summary,indent=2));print("RESULTS:",folder)
if __name__=="__main__":main()
