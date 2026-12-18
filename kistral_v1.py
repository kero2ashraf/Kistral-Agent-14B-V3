#!/usr/bin/env python3
"""Local agent and reproducible pilot benchmark for Kistral-14B."""
import argparse, ast, csv, json, math, operator, os, pathlib, platform, statistics, time, urllib.request
BASE = os.getenv("KISTRAL_MODEL", "ministral-3:14b")
URL = "http://127.0.0.1:11434/api/chat"
RECORDS = {"AX17":{"stock":17,"price":42}, "BX24":{"stock":6,"price":83},
           "CX31":{"stock":29,"price":15}, "DX42":{"stock":11,"price":68},
           "EX53":{"stock":3,"price":117}, "FX64":{"stock":24,"price":33}}
OPS={ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul,
     ast.FloorDiv:operator.floordiv, ast.Div:operator.truediv, ast.Mod:operator.mod,
     ast.Eq:operator.eq, ast.Lt:operator.lt, ast.LtE:operator.le, ast.Gt:operator.gt,
     ast.GtE:operator.ge, ast.NotEq:operator.ne}
def expression(src, x=0, y=0):
    """Evaluate a narrow expression language, never Python eval/exec."""
    if not isinstance(src,str) or len(src)>200: raise ValueError("expression too long")
    tree=ast.parse(src,mode="eval")
    if sum(1 for _ in ast.walk(tree))>70: raise ValueError("expression too complex")
    def check(v):
        if type(v) not in (int,float,bool) or not math.isfinite(v) or abs(v)>10**10:
            raise ValueError("numeric limit")
        return v
    def walk(n):
        if isinstance(n,ast.Constant): return check(n.value)
        if isinstance(n,ast.Name) and n.id in ("x","y"): return check({"x":x,"y":y}[n.id])
        if isinstance(n,ast.BinOp) and type(n.op) in OPS: return check(OPS[type(n.op)](walk(n.left),walk(n.right)))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)): return check(walk(n.operand)*(1 if isinstance(n.op,ast.UAdd) else -1))
        if isinstance(n,ast.Compare) and len(n.ops)==1 and type(n.ops[0]) in OPS: return OPS[type(n.ops[0])](walk(n.left),walk(n.comparators[0]))
        if isinstance(n,ast.IfExp): return walk(n.body if walk(n.test) else n.orelse)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ("min","max","abs") and not n.keywords:
            return check({"min":min,"max":max,"abs":abs}[n.func.id](*[walk(a) for a in n.args]))
        raise ValueError("unsupported expression")
    return walk(tree.body)
def tool(name,args):
    try:
        if name=="calculate": return {"value":expression(args["expression"])}
        if name=="lookup": return RECORDS.get(args["sku"],{"error":"SKU not found"})
        if name=="test_expression": return {"value":expression(args["expression"],args["x"],args["y"])}
        return {"error":"Unknown tool"}
    except Exception as e: return {"error":str(e)}
TOOLS="""Available tools:
calculate: {"expression":"(8+3)*4"}
lookup: {"sku":"AX17"} returns stock and price from a synthetic store database.
test_expression: {"expression":"x+y","x":2,"y":3} evaluates a restricted arithmetic Python expression.
No shell or external files. Only these tools are available.
For a tool call return {"action":"tool","name":"calculate","args":{"expression":"..."}}
To answer return {"action":"final","answer":...}. Answer a question using the requested format.
Do not invent tool results."""
def request(messages, budget=384):
    payload={"model":BASE,"messages":messages,"stream":False,"format":"json",
             "options":{"num_ctx":4096,"temperature":0,"num_predict":budget,"seed":42},"keep_alive":"10m"}
    req=urllib.request.Request(URL,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=600) as r: d=json.load(r)
    content=d["message"]["content"]
    try: obj=json.loads(content)
    except json.JSONDecodeError: obj={"invalid_response":content}
    if not isinstance(obj,dict): obj={"invalid_response":obj}
    return obj, d.get("prompt_eval_count",0), d.get("eval_count",0)
def run(prompt,mode,call=request):
    start=time.monotonic(); calls=[]; trace=[]; inp=out=0
    def ask(msgs,budget=384):
        nonlocal inp,out
        obj,i,o=call(msgs,budget); inp+=i;out+=o;calls.append(obj)
        return obj
    base_system='Return exactly one JSON object {"action":"final","answer":...}. Respond accurately.'
    messages=[{"role":"system","content":base_system if mode=="Direct" else "You are a local task-solving agent. Use the following JSON protocol and tools when useful.\n"+TOOLS},
              {"role":"user","content":prompt}]
    draft=None
    for _ in range(1 if mode=="Direct" else 5):
        obj=ask(messages)
        if obj.get("action")=="final" and "answer" in obj: draft=obj["answer"]; break
        if mode=="Direct" or obj.get("action")!="tool": break
        args=obj.get("args",{})
        result=tool(obj.get("name"),args if isinstance(args,dict) else {})
        event={"call":obj,"result":result};trace.append(event)
        messages.append({"role":"assistant","content":json.dumps(obj)})
        messages.append({"role":"user","content":"Trusted tool result: "+json.dumps(result)+"\nContinue using the given result."})
    answer=draft
    if mode=="Kistral" and draft is not None:
        review=ask([{"role":"system","content":'You are a verifier. Check the proposed answer against the task and actual tool results. If needed correct it. Return {"action":"final","answer":...}. Keep the requested answer type.'},
                    {"role":"user","content":json.dumps({"task":prompt,"draft":draft,"tool_results":trace})}])
        if review.get("action")=="final" and "answer" in review: answer=review["answer"]
    return {"answer":answer,"draft":draft,"seconds":round(time.monotonic()-start,3),
            "input_tokens":inp,"output_tokens":out,"requests":len(calls),"tool_calls":len(trace),"trace":trace,"responses":calls}
def tasks(n):
    groups={}
    groups["Arithmetic"]=[(f"Calculate ({a} * {b} + {c}) // {d}. Return an integer.",(a*b+c)//d,None) for a,b,c,d in [(413,57,16,11),(907,36,7,13),(635,82,29,17),(289,71,10,9),(739,43,3,8),(526,89,12,15)]]
    groups["Tool retrieval"]=[(f"Look up SKU {sku} in the store and return its stock times its unit price as an integer. Do not guess.",r["stock"]*r["price"],None) for sku,r in RECORDS.items()]
    groups["Code tracing"]=[(f"What integer does this Python snippet print?\ns = 0\nfor i in range({a}):\n    if i % {b} != 0:\n        s += i * {c}\nprint(s)",sum(i*c for i in range(a) if i%b!=0),None) for a,b,c in [(11,3,2),(17,4,3),(15,5,2),(22,7,4),(19,6,3),(23,5,2)]]
    groups["Instructions"]=[(f"Return a JSON array of the even integers from {a} through {b} inclusive, in descending order. Do not include odd numbers.",[i for i in range(b,a-1,-1) if i%2==0],None) for a,b in [(2,15),(7,24),(13,29),(4,22),(9,32),(17,37)]]
    specs=[("larger of x and y minus the smaller",lambda x,y:abs(x-y)),("x rounded down to a multiple of positive y",lambda x,y:x//y*y),("2*x if x is greater than y, otherwise x+y",lambda x,y:2*x if x>y else x+y),("the remainder of x divided by positive y",lambda x,y:x%y),("smaller of x*x and y*y",lambda x,y:min(x*x,y*y)),("absolute difference of 3*x and 2*y",lambda x,y:abs(3*x-2*y))]
    groups["Expression coding"]=[(f"Write a single Python expression using variables x and y for: {desc}. Allowed operations: arithmetic, comparisons, min, max, abs, conditional expression. Return the expression as a string, no assignment or function definition.",None,fn) for desc,fn in specs]
    return [(cat,f"{cat}-{i+1}",q,expected,fn) for cat,ls in groups.items() for i,(q,expected,fn) in enumerate(ls[:n])]
def correct(answer,expected,fn):
    if fn is not None:
        try: return all(expression(answer,x,y)==fn(x,y) for x,y in [(0,1),(3,2),(7,7),(23,6),(-9,4),(11,12),(19,5),(-3,2)])
        except Exception: return False
    return type(answer)==type(expected) and answer==expected
def chart(rows,folder):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    modes=["Direct","Tools","Kistral"]; categories=list(dict.fromkeys(r["category"] for r in rows))+["Overall"]
    def select(cat,m): return [r for r in rows if r["mode"]==m and (cat=="Overall" or r["category"]==cat)]
    scores=[[100*statistics.mean(r["correct"] for r in select(cat,m)) for cat in categories] for m in modes]
    fig,ax=plt.subplots(figsize=(12,7),facecolor="#101624");ax.set_facecolor("#101624")
    colors=["#8ea3b8","#e1ad55","#60d5aa"]
    for j,m in enumerate(modes):
        xs=[i+(j-1)*.24 for i in range(len(categories))]
        bars=ax.bar(xs,scores[j],.23,label=m,color=colors[j]);ax.bar_label(bars,fmt="%.0f%%",padding=3,color="white",fontsize=9)
    ax.set_ylim(0,122); ax.set_xticks(range(len(categories)),categories,rotation=15,ha="right");ax.tick_params(colors="white");ax.set_ylabel("Exact task success (%)",color="white");ax.spines[:].set_visible(False);ax.legend(facecolor="#101624",labelcolor="white",loc="upper left",ncols=3)
    fig.text(.07,.96,"KISTRAL-14B | LOCAL BENCHMARK",color="white",fontsize=20,weight="bold")
    fig.text(.07,.915,f"Ministral 3 14B Q4 | {len(select('Overall','Direct'))} custom tasks per configuration | Direct / tool-enabled / tools + verifier",color="#b9c8d6",fontsize=10)
    stats="  •  ".join(f"{m}: median {statistics.median(r['seconds'] for r in select('Overall',m)):.1f}s, mean {statistics.mean(r['output_tokens'] for r in select('Overall',m)):.0f} output tokens" for m in modes)
    fig.text(.07,.025,stats,color="#b9c8d6",fontsize=9)
    fig.subplots_adjust(top=.85,bottom=.19,left=.07,right=.97);fig.savefig(folder/"Kistral_Benchmark.png",dpi=180);plt.close(fig)
def benchmark(n):
    folder=pathlib.Path("results")/time.strftime("%Y%m%d-%H%M%S");folder.mkdir(parents=True,exist_ok=False);rows=[]
    print("Warming model...",flush=True);request([{"role":"user","content":'Return {"ready":true}'}],32)
    for cat,id,q,expected,fn in tasks(n):
        for mode in ("Direct","Tools","Kistral"):
            result=run(q,mode);ok=correct(result["answer"],expected,fn)
            row={"category":cat,"task":id,"mode":mode,"correct":int(ok),"seconds":result["seconds"],"input_tokens":result["input_tokens"],"output_tokens":result["output_tokens"],"requests":result["requests"],"tool_calls":result["tool_calls"],"answer":json.dumps(result["answer"])}
            rows.append(row)
            with (folder/"traces.jsonl").open("a") as f: f.write(json.dumps({"task":id,"question":q,"mode":mode,"expected":expected,"correct":ok,**result})+"\n")
            with (folder/"benchmark.csv").open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerows(rows)
            print(f"{id:27} {mode:8} {'PASS' if ok else 'FAIL'} {result['seconds']}s",flush=True)
    (folder/"metadata.json").write_text(json.dumps({"model":BASE,"platform":platform.platform(),"python":platform.python_version(),"tasks_per_configuration":len(tasks(n)),"context":4096,"temperature":0,"seed":42,"benchmark":"custom pilot, not official Terminal-Bench"},indent=2))
    chart(rows,folder);print("RESULTS:",folder)
def main():
    p=argparse.ArgumentParser();p.add_argument("--benchmark",action="store_true");p.add_argument("--full",action="store_true");p.add_argument("--ask");args=p.parse_args()
    if args.benchmark: benchmark(6 if args.full else 2)
    elif args.ask: print(json.dumps(run(args.ask,"Kistral"),indent=2))
    else: p.print_help()
if __name__=="__main__": main()
