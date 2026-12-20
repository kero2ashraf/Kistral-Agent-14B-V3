#!/usr/bin/env python3
"""V3.1.3 live integration checks. Uses actual local Ollama; never mocks by default."""
from __future__ import annotations
import argparse, csv, hashlib, json, platform, time, urllib.request, pathlib
from datetime import datetime, timezone
from chat_core import chat_turn, answer_text, model_status, _language_matches
import kistral

def exact(value):
    return lambda r: type(r.get("answer")) is type(value) and r["answer"] == value

def text_exact(value):
    return lambda r: isinstance(r.get("answer"),str) and r["answer"].strip()==value

def with_tool(value, name):
    return lambda r: exact(value)(r) and any(
        x.get("call",{}).get("name")==name and isinstance(x.get("result"),dict)
        and "error" not in x["result"] for x in r.get("trace",[]))

def expression_ok(r):
    a=r.get("answer")
    if not isinstance(a,str):return False
    for x,y in [(0,2),(9,3),(-4,8),(7,-2)]:
        result=kistral.tools("test_expression",{"expression":a,"x":x,"y":y})
        if result.get("value")!=abs(x-y):return False
    return True

# Each case has a session ID. Independent sessions never share dialogue.
CASES=[
 ("01_arithmetic","math","Calculate 125 * 48 + 350. Return an integer.",exact(6350),"6350"),
 ("02_followup","math","Double your previous numeric answer. Return an integer.",exact(12700),"12700"),
 ("03_inventory","inventory","Use store lookup. Return the combined inventory value for AX17 and BX24 as an integer.",with_tool(1212,"inventory_value"),"1212; successful inventory_value tool"),
 ("04_code_trace","trace","What integer does this Python snippet print?\ns = 0\nfor i in range(5):\n    s += i\nprint(s)",with_tool(10,"trace_python"),"10; successful trace_python tool"),
 ("05_array","array","Return a JSON array of the even integers from 2 through 10 inclusive, in descending order.",with_tool([10,8,6,4,2],"integer_range"),"[10,8,6,4,2]; successful integer_range tool"),
 ("06_expression","expression","Write a single Python expression using variables x and y for the absolute difference of x and y. Return the expression as a string.",expression_ok,"Expression passes four safe test inputs"),
 ("07_memory_setup","memory","For this conversation my project label is Noria-72. Confirm by replying exactly OK.",text_exact("OK"),"OK"),
 ("08_memory_recall","memory","What is my project label? Reply with only the exact label.",text_exact("Noria-72"),"Noria-72"),
 ("09_session_isolation","fresh","What is my project label? If I have not told you in this conversation, reply exactly UNKNOWN.",text_exact("UNKNOWN"),"UNKNOWN"),
 ("10_arabic_math","arabic_math","احسب حاصل ضرب 12 في 7. Return an integer.",exact(84),"84"),
 ("11_english_chat","english","Explain the difference between machine learning and deep learning in 2 or 3 sentences.",None,"Manual: relevant, accurate English explanation; deep learning uses multilayer neural networks."),
 ("12_arabic_chat","arabic","اشرح بالعربية الفرق بين تعلم الآلة والتعلم العميق في جملتين.",None,"Manual: Arabic, relevant, accurate distinction; deep learning uses multilayer neural networks."),
]

def greeting_check(language):
    return lambda r: r.get("route")=="quick_template" and r.get("requests")==0 and _language_matches(r.get("answer") or "",language)

CASES += [
 ("13_hello_auto_en","hello_en","hello",greeting_check("en"),"English greeting; zero model requests"),
 ("14_hello_auto_ar","hello_ar","مرحبا",greeting_check("ar"),"Arabic greeting; zero model requests"),
 ("15_forced_ar","forced_ar","hello",greeting_check("ar"),"Arabic greeting with selector; zero model requests"),
 ("16_forced_en","forced_en","مرحبا",greeting_check("en"),"English greeting with selector; zero model requests"),
 ("17_forced_ar_prose","forced_ar_prose","Explain why the sky appears blue in two sentences.",None,"Manual: Arabic, relevant and accurate explanation of scattering."),
 ("18_forced_en_prose","forced_en_prose","اشرح سبب ظهور السماء باللون الأزرق في جملتين.",None,"Manual: English, relevant and accurate explanation of scattering."),
]
PREFERENCES={"15_forced_ar":"ar","16_forced_en":"en","17_forced_ar_prose":"ar","18_forced_en_prose":"en"}

def run_cases(turn=chat_turn):
    histories={}; rows=[]
    for name,session,prompt,check,expected in CASES:
        history=histories.setdefault(session,[]); started=time.monotonic()
        try:
            r=turn(prompt,history,language_preference=PREFERENCES[name]) if name in PREFERENCES else turn(prompt,history)
            status=("REVIEW" if r.get("answer") is not None else "FAIL") if check is None else ("PASS" if check(r) else "FAIL")
            if r.get("answer") is not None:
                history.extend([{"role":"user","content":prompt},{"role":"assistant","content":answer_text(r["answer"])}])
            row={"case":name,"session":session,"status":status,"prompt":prompt,"language_preference":PREFERENCES.get(name,"auto"),"expected":expected,"elapsed_seconds":round(time.monotonic()-started,3),"result":r}
        except Exception as ex:
            # Do not conflate transport failure with incorrect model answers.
            row={"case":name,"session":session,"status":"ERROR","prompt":prompt,"language_preference":PREFERENCES.get(name,"auto"),"expected":expected,"elapsed_seconds":round(time.monotonic()-started,3),"error":str(ex)}
        rows.append(row)
        print(f"{name}: {row['status']} ({row['elapsed_seconds']:.2f}s)",flush=True)
    return rows

def write_results(rows,folder,model_info):
    folder.mkdir(parents=True,exist_ok=True)
    counts={s:sum(r["status"]==s for r in rows) for s in ("PASS","FAIL","ERROR","REVIEW")}
    meta={"benchmark":"Kistral V3.1.3 live chat checks","model":kistral.BASE,"model_info":model_info,
          "platform":platform.platform(),"python":platform.python_version(),"time_utc":datetime.now(timezone.utc).isoformat(),
          "code_sha256":{name:hashlib.sha256(pathlib.Path(__file__).with_name(name).read_bytes()).hexdigest() for name in ("kistral.py","chat_core.py","live_chat_test.py")},
          "counts":counts,"note":"Project-authored live integration checks, not external model benchmark. REVIEW requires human assessment."}
    (folder/"results.json").write_text(json.dumps({"metadata":meta,"cases":rows},ensure_ascii=False,indent=2),encoding="utf-8")
    with (folder/"summary.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(["case","status","expected","actual","seconds","tool_calls","verification"])
        for row in rows:
            r=row.get("result",{})
            w.writerow([row["case"],row["status"],row["expected"],json.dumps(r.get("answer"),ensure_ascii=False),row["elapsed_seconds"],r.get("tool_calls"),r.get("verification")])
    with (folder/"manual_review.txt").open("w",encoding="utf-8") as f:
        for row in rows:
            if row["status"]=="REVIEW":
                f.write(f"{row['case']}\nRubric: {row['expected']}\nAnswer: {answer_text(row['result']['answer'])}\nHuman assessment: [PASS / FAIL]\n\n")
    return counts

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output",default="chat_validation_results")
    a=ap.parse_args()
    state,model=model_status()
    if state!="ready":
        raise SystemExit(f"Ollama status: {state}. Start Ollama and run ollama pull {model}. No inference performed.")
    print(f"Running local inference with {model} for agentic cases; exact greeting cases use local templates. No mock model.",flush=True)
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags",timeout=5) as r:
            data=json.load(r)
        info=[x for x in data.get("models",[]) if x.get("name")==model or x.get("model")==model]
    except Exception:info=[]
    folder=pathlib.Path(a.output)/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    counts=write_results(run_cases(),folder,info)
    print(json.dumps(counts,indent=2))
    print("RESULTS:",folder)
    print("REVIEW is not a pass; inspect manual_review.txt for the two open-ended answers.")
    if counts["FAIL"] or counts["ERROR"]:raise SystemExit(1)
if __name__=="__main__":main()
