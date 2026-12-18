#!/usr/bin/env python3
"""Kistral-14B v2: bounded tools, evidence-preserving verification, local benchmark."""
import argparse, ast, csv, json, math, operator, pathlib, platform, re, statistics, time, urllib.request
import kistral_v1 as v1
BASE=v1.BASE
MAX_NODES=200
MAX_STEPS=12000
OPS={**v1.OPS,ast.NotEq:operator.ne}
def number(x):
    if type(x) not in (int,float,bool) or not math.isfinite(x) or abs(x)>10**12:
        raise ValueError("numeric bound exceeded")
    return x
def trace_python(code):
    """Interpret a restricted Python AST. No exec/eval, filesystem or shell."""
    if not isinstance(code,str) or len(code)>3000: raise ValueError("code length limit")
    tree=ast.parse(code)
    if len(list(ast.walk(tree)))>MAX_NODES: raise ValueError("AST size limit")
    env={}; outputs=[]; steps=0
    def tick():
        nonlocal steps
        steps+=1
        if steps>MAX_STEPS: raise ValueError("step budget exceeded")
    def exp(n):
        tick()
        if isinstance(n,ast.Constant): return number(n.value)
        if isinstance(n,ast.Name) and n.id in env: return env[n.id]
        if isinstance(n,ast.BinOp) and type(n.op) in OPS: return number(OPS[type(n.op)](exp(n.left),exp(n.right)))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)): return number(exp(n.operand)*(1 if isinstance(n.op,ast.UAdd) else -1))
        if isinstance(n,ast.Compare) and len(n.ops)==1 and type(n.ops[0]) in OPS: return OPS[type(n.ops[0])](exp(n.left),exp(n.comparators[0]))
        if isinstance(n,ast.IfExp):return exp(n.body if exp(n.test) else n.orelse)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ("min","max","abs") and not n.keywords: return number({"min":min,"max":max,"abs":abs}[n.func.id](*map(exp,n.args)))
        raise ValueError("unsupported expression: "+type(n).__name__)
    def block(stmts):
        for s in stmts:
            tick()
            if isinstance(s,ast.Assign) and len(s.targets)==1 and isinstance(s.targets[0],ast.Name):
                env[s.targets[0].id]=exp(s.value)
            elif isinstance(s,ast.AugAssign) and isinstance(s.target,ast.Name) and s.target.id in env and type(s.op) in OPS:
                env[s.target.id]=number(OPS[type(s.op)](env[s.target.id],exp(s.value)))
            elif isinstance(s,ast.If):
                block(s.body if exp(s.test) else s.orelse)
            elif isinstance(s,ast.For) and isinstance(s.target,ast.Name) and isinstance(s.iter,ast.Call) and isinstance(s.iter.func,ast.Name) and s.iter.func.id=="range" and not s.iter.keywords and not s.orelse:
                args=[exp(a) for a in s.iter.args]
                if not 1<=len(args)<=3 or any(type(a)!=int for a in args): raise ValueError("invalid range")
                seq=range(*args)
                if len(seq)>1000: raise ValueError("range bound exceeded")
                for val in seq:
                    tick();env[s.target.id]=val;block(s.body)
            elif isinstance(s,ast.Expr) and isinstance(s.value,ast.Call) and isinstance(s.value.func,ast.Name) and s.value.func.id=="print" and len(s.value.args)==1 and not s.value.keywords:
                outputs.append(exp(s.value.args[0]))
                if len(outputs)>100:raise ValueError("output limit")
            else: raise ValueError("unsupported statement: "+type(s).__name__)
    # Reject unsupported syntax everywhere, including unreachable branches.
    allowed=(ast.Module,ast.Assign,ast.AugAssign,ast.For,ast.If,ast.Expr,ast.Name,ast.Load,ast.Store,ast.Call,ast.Constant,ast.BinOp,ast.UnaryOp,ast.Compare,ast.IfExp,ast.UAdd,ast.USub,*OPS)
    if any(not isinstance(n,allowed) for n in ast.walk(tree)): raise ValueError("unsupported syntax")
    block(tree.body)
    if not outputs: raise ValueError("no print output")
    return {"outputs":outputs,"steps":steps}
def integer_range(start,end,parity="all",order="ascending"):
    if type(start)!=int or type(end)!=int or start>end or end-start>1000:
        raise ValueError("invalid interval or range limit")
    if parity not in ("all","even","odd") or order not in ("ascending","descending"):
        raise ValueError("invalid parity/order")
    seq=[n for n in range(start,end+1) if parity=="all" or n%2==(0 if parity=="even" else 1)]
    return {"values":seq if order=="ascending" else seq[::-1]}
def tools(name,args):
    try:
        if name=="trace_python":return trace_python(args["code"])
        if name=="integer_range":return integer_range(**args)
        return v1.tool(name,args)
    except Exception as e:return {"error":str(e)}
PROTO="""You are Kistral, a tool-using agent. Return ONE compact JSON object. Never put reasoning, markdown, or explanation inside an answer when an integer, array, or expression is requested.
Tools:
calculate {"expression":"17*42"} (arithmetic only)
lookup {"sku":"AX17"} (synthetic store)
test_expression {"expression":"x+y","x":2,"y":3}
trace_python {"code":"s=0\nfor i in range(3):\n    s+=i\nprint(s)"} (bounded Python arithmetic programs, for-range, if, print)
integer_range {"start":1,"end":9,"parity":"even","order":"descending"} (inclusive)
Tool request format: {"action":"tool","name":"calculate","args":{"expression":"17*42"}}
Final format: {"action":"final","answer":714}
Use trace_python for complete snippets, not test_expression. Never repeat the same failed tool request. Return values in exactly the type requested. Do not claim a tool ran unless its result is present."""
def typed(prompt):
    p=prompt.lower()
    if "json array" in p:return "array"
    if "single python expression" in p:return "expression"
    if "integer" in p and ("return" in p or "what integer" in p):return "integer"
    return "any"
def valid_type(a,t):
    return (t=="any" and a is not None) or (t=="integer" and type(a)==int) or (t=="array" and isinstance(a,list) and all(type(x)==int for x in a)) or (t=="expression" and type(a)==str and len(a)<=200)
def contract(prompt):
    """Parse only explicit user-provided executable specifications. Never sees grading keys."""
    # Python fenced block or multiline snippet after a question.
    blocks=re.findall(r"```(?:python)?\s*\n(.*?)\n```",prompt,re.S)
    if not blocks and "\n" in prompt and "print(" in prompt:
        blocks=[prompt.split("\n",1)[1].strip()]
    if len(blocks)==1 and "print(" in blocks[0] and ("print" in prompt.lower() or "output" in prompt.lower()):
        r=tools("trace_python",{"code":blocks[0]})
        if "outputs" in r and len(r["outputs"])==1:return {"name":"trace_python","args":{"code":blocks[0]},"result":r,"answer":r["outputs"][0]}
    # General inclusive integer range constraint in natural-language explicit requests.
    m=re.search(r"\b(even|odd|all)\s+integers\s+from\s+(-?\d+)\s+(?:through|to)\s+(-?\d+)\s+inclusive",prompt,re.I)
    order=re.search(r"\b(ascending|descending)\s+order\b",prompt,re.I)
    if m and order and typed(prompt)=="array":
        a={"start":int(m[2]),"end":int(m[3]),"parity":m[1].lower(),"order":order[1].lower()}
        r=tools("integer_range",a)
        if "values" in r:return {"name":"integer_range","args":a,"result":r,"answer":r["values"]}
    return None
def request(messages,budget=512):
    return v1.request(messages,budget)
def run(prompt,call=request):
    start=time.monotonic();responses=[];trace=[];inp=out=0;seen=set();draft=None
    typ=typed(prompt); evidence=contract(prompt)
    def ask(messages,budget=512):
        nonlocal inp,out
        obj,i,o=call(messages,budget);inp+=i;out+=o;responses.append(obj);return obj
    msgs=[{"role":"system","content":PROTO+f"\nExpected answer type: {typ}."},{"role":"user","content":prompt}]
    # Controller executes deterministically parsed user specifications as explicit tools.
    if evidence:
        e={"call":{"action":"tool","name":evidence["name"],"args":evidence["args"]},"result":evidence["result"],"source":"controller"}
        trace.append(e);msgs.append({"role":"user","content":"Trusted tool result for the exact task: "+json.dumps(e)})
    for i in range(1 if evidence else 5):
        obj=ask(msgs)
        if obj.get("action")=="final" and valid_type(obj.get("answer"),typ):draft=obj["answer"];break
        if obj.get("action")=="tool":
            args=obj.get("args",{});key=json.dumps([obj.get("name"),args],sort_keys=True)
            result={"error":"repeated call; choose a different tool or answer"} if key in seen else tools(obj.get("name"),args if isinstance(args,dict) else {})
            seen.add(key);trace.append({"call":obj,"result":result,"source":"model"})
            msgs.extend([{"role":"assistant","content":json.dumps(obj)},{"role":"user","content":"Trusted tool result: "+json.dumps(result)}])
        else:
            msgs.append({"role":"user","content":f"Invalid answer or type. Return a compact JSON final object with answer type {typ}, or call a tool."})
    # Evidence from the exact user-provided specification takes precedence over an LLM draft.
    if evidence and valid_type(evidence["answer"],typ):
        answer=evidence["answer"]; decision="verified_with_executable_specification"
    elif draft is not None:
        # An independent review may identify errors, but a changed answer needs successful
        # external evidence. Preserve a valid draft where review has no objective evidence.
        review=ask([{"role":"system","content":'Review the draft using actual tool evidence. Return compact JSON {"action":"review","decision":"keep" or "revise","answer":...,"evidence_index":0}. Revise only if a successful tool result directly supports the corrected answer. evidence_index refers to zero-based tool result index. No invented evidence.'},
                    {"role":"user","content":json.dumps({"task":prompt,"draft":draft,"answer_type":typ,"tool_results":trace})}])
        answer=draft;decision="draft_preserved"
        idx=review.get("evidence_index")
        if review.get("decision")=="revise" and type(idx)==int and 0<=idx<len(trace) and valid_type(review.get("answer"),typ):
            result=trace[idx]["result"];candidate=review["answer"]
            # Exact type and value match a tool result; free-form changes are rejected.
            if isinstance(result,dict) and "error" not in result and any(type(candidate)==type(result.get(k)) and candidate==result[k] for k in ("value","values") if k in result):
                answer=candidate;decision="evidence_supported_revision"
    else:
        answer=None;decision="no_valid_answer"
    return {"answer":answer,"draft":draft,"verification":decision,"seconds":round(time.monotonic()-start,3),"input_tokens":inp,"output_tokens":out,"requests":len(responses),"tool_calls":len(trace),"trace":trace,"responses":responses}
def holdout():
    groups=[]
    def add(cat,q,ans,fn=None):groups.append((cat,f"{cat}-H{1+sum(x[0]==cat for x in groups)}",q,ans,fn))
    for a,b,c,d in [(652,73,31,19),(517,86,17,23),(983,47,9,11),(347,59,12,14),(871,38,13,7),(764,92,24,27)]:
        add("Arithmetic",f"Return integer result of ({a} * {b} - {c}) // {d}.",(a*b-c)//d)
    skus=list(v1.RECORDS)
    for i,sku in enumerate(skus):
        other=skus[(i+1)%len(skus)]; a,b=v1.RECORDS[sku],v1.RECORDS[other]
        add("Tool retrieval",f"Use store lookup. Return the combined inventory value for {sku} and {other} as an integer.",a["stock"]*a["price"]+b["stock"]*b["price"])
    for n,m in [(7,2),(9,3),(12,4),(14,5),(17,6),(19,7)]:
        add("Code tracing",f"What integer does this Python snippet print?\ns = 1\nfor i in range(1, {n}):\n    if i % {m} == 0:\n        s -= i\n    else:\n        s += i * 2\nprint(s)",1+sum(-i if i%m==0 else 2*i for i in range(1,n)))
    for a,b,p,o in [(-7,7,"odd","ascending"),(2,13,"all","descending"),(9,25,"even","ascending"),(-12,-2,"even","descending"),(5,19,"odd","descending"),(-4,8,"all","ascending")]:
        add("Instructions",f"Return a JSON array of the {p} integers from {a} to {b} inclusive, in {o} order.",integer_range(a,b,p,o)["values"])
    fs=[("the negative absolute difference between x and y",lambda x,y:-abs(x-y)),("x plus twice y when x is nonnegative; otherwise x minus y",lambda x,y:x+2*y if x>=0 else x-y),("the maximum of x and y multiplied by the minimum of x and y",lambda x,y:max(x,y)*min(x,y)),("the remainder of x plus y divided by positive y",lambda x,y:(x+y)%y),("square of the difference",lambda x,y:(x-y)*(x-y)),("x doubled if x equals y, x+y otherwise",lambda x,y:2*x if x==y else x+y)]
    for desc,fn in fs:add("Expression coding",f"Write a single Python expression using x and y for {desc}. Return the expression as a string.",None,fn)
    return groups
def benchmark(suite):
    data=v1.tasks(2 if suite=="pilot" else 6) if suite!="holdout" else holdout()
    folder=pathlib.Path("results")/time.strftime("%Y%m%d-%H%M%S");folder.mkdir(parents=True,exist_ok=False)
    rows=[];modes=["Direct","Tools","Kistral v1","Kistral v2"]
    print("Warming model...",flush=True);request([{"role":"user","content":'Return {"ready":true}'}],32)
    for cat,id,q,expected,fn in data:
        for mode in modes:
            res=run(q) if mode=="Kistral v2" else v1.run(q,"Kistral" if mode=="Kistral v1" else mode)
            ok=v1.correct(res["answer"],expected,fn)
            row={"category":cat,"task":id,"mode":mode,"correct":int(ok),"seconds":res["seconds"],"input_tokens":res["input_tokens"],"output_tokens":res["output_tokens"],"requests":res["requests"],"tool_calls":res["tool_calls"],"answer":json.dumps(res["answer"])}
            rows.append(row)
            with (folder/"traces.jsonl").open("a") as f:f.write(json.dumps({"task":id,"question":q,"mode":mode,"expected":expected,"correct":ok,**res})+"\n")
            with (folder/"benchmark.csv").open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerows(rows)
            print(f"{id:25} {mode:12} {'PASS' if ok else 'FAIL'} {res['seconds']}s",flush=True)
    (folder/"metadata.json").write_text(json.dumps({"model":BASE,"platform":platform.platform(),"suite":suite,"tasks_per_configuration":len(data),"configs":modes,"note":"Custom tests. Regression suite was used to design v2; holdout uses new instances and is not independent external benchmarking."},indent=2))
    chart(rows,folder,suite)
    print("RESULTS:",folder)
def chart(rows,folder,suite):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    modes=["Direct","Tools","Kistral v1","Kistral v2"];cats=list(dict.fromkeys(r["category"] for r in rows))+["Overall"]
    def sel(cat,m):return [r for r in rows if r["mode"]==m and (cat=="Overall" or cat==r["category"])]
    fig,ax=plt.subplots(figsize=(13,7.5),facecolor="#101624");ax.set_facecolor("#101624");colors=["#8ea3b8","#e1ad55","#b08cfa","#60d5aa"]
    for j,m in enumerate(modes):
        bars=ax.bar([i+(j-1.5)*.20 for i in range(len(cats))],[100*statistics.mean(r["correct"] for r in sel(cat,m)) for cat in cats],.19,label=m,color=colors[j])
        ax.bar_label(bars,fmt="%.0f%%",padding=3,color="white",fontsize=9)
    ax.set_ylim(0,122);ax.set_xticks(range(len(cats)),cats,rotation=12,ha="right");ax.tick_params(colors="white");ax.set_ylabel("Exact task success (%)",color="white");ax.spines[:].set_visible(False);ax.legend(facecolor="#101624",labelcolor="white",loc="upper left",ncols=4)
    fig.text(.07,.96,"KISTRAL-14B | V2 AGENTIC BENCHMARK",color="white",fontsize=20,weight="bold")
    fig.text(.07,.915,f"Ministral 3 14B Q4 | {len(sel('Overall','Direct'))} tasks/configuration | {suite} custom suite",color="#b9c8d6",fontsize=10)
    fig.text(.07,.035," • ".join(f"{m}: {statistics.median(r['seconds'] for r in sel('Overall',m)):.1f}s median" for m in modes),color="#b9c8d6",fontsize=9)
    fig.subplots_adjust(top=.85,bottom=.19,left=.07,right=.97);fig.savefig(folder/"Kistral_Benchmark.png",dpi=180);plt.close(fig)
    with (folder/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["category",*modes]);w.writerows([[cat,*[f"{100*statistics.mean(r['correct'] for r in sel(cat,m)):.2f}" for m in modes]] for cat in cats])
def main():
    p=argparse.ArgumentParser();p.add_argument("--ask");p.add_argument("--benchmark",action="store_true");p.add_argument("--full",action="store_true");p.add_argument("--holdout",action="store_true");args=p.parse_args()
    if args.ask:print(json.dumps(run(args.ask),indent=2))
    elif args.benchmark:benchmark("holdout" if args.holdout else "regression" if args.full else "pilot")
    else:p.print_help()
if __name__=="__main__":main()
