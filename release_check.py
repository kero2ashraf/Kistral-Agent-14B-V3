#!/usr/bin/env python3
"""Fail-closed final acceptance check. Run on the machine that hosts Ollama."""
import argparse, io, json, platform, re, sys, time, unittest, shutil, subprocess, tempfile
from pathlib import Path
from chat_core import chat_turn, model_status, usable_answer, _language_matches
from jobs import Job

class IncompleteCheck(Exception): pass

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline",action="store_true",help="Run regression suite only; never certifies live release.")
    parser.add_argument("--dictation-wav",type=Path,help="Optional WAV saying 'Kistral local intelligence'. On Mac a synthetic sample is otherwise used.")
    parser.add_argument("--ui-checked",action="store_true",help="Use only after manually passing UI checklist in FINAL_RELEASE.md.")
    args=parser.parse_args()
    report={"version":"3.2.0","platform":platform.platform(),"python":sys.version,"checks":[]}
    def check(name,fn):
        start=time.monotonic()
        try:
            detail=fn()
            status="PASS"
        except IncompleteCheck as exc:
            status="PENDING";detail=str(exc)
        except Exception as exc:
            status="FAIL";detail=str(exc)
        report["checks"].append({"name":name,"status":status,"seconds":round(time.monotonic()-start,3),"detail":detail})
        print(f"{status}: {name} — {detail}",flush=True)
    def pending(name,reason):
        report["checks"].append({"name":name,"status":"PENDING","detail":reason})
        print(f"PENDING: {name} — {reason}",flush=True)
    def require(ok,message):
        if not ok:raise AssertionError(message)
    def regressions():
        suite=unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parent))
        r=unittest.TextTestRunner(verbosity=1).run(suite)
        require(r.wasSuccessful(),f"{len(r.failures)} failures; {len(r.errors)} errors")
        if r.skipped:raise IncompleteCheck(f"{r.testsRun-len(r.skipped)}/{r.testsRun} passed; {len(r.skipped)} skipped; install missing dependencies")
        return f"{r.testsRun}/{r.testsRun} passed"
    check("Regression suite (includes OCR and worker cancellation)",regressions)
    state,model=model_status()
    if args.offline or state!="ready":
        pending("Live Ollama integration","Offline-only run" if args.offline else f"Ollama status: {state}, model: {model}")
    else:
        def ask(prompt,validate,**kw):
            previews=[]
            r=chat_turn(prompt,on_preview=previews.append,**kw)
            require(r["requests"]>0,"Expected a real model request")
            require(validate(r),f"Unexpected or incomplete answer: {str(r.get('answer'))[:500]}")
            return {"seconds":r["seconds"],"first_visible_seconds":r.get("first_preview_seconds"),"requests":r["requests"],"answer":r["answer"]}
        check("English live",lambda:ask("What is the capital of France? Reply in one sentence.",lambda r:"paris" in str(r["answer"]).lower()))
        check("Arabic live",lambda:ask("اشرح مفهوم الشبكات العصبية في جملة واحدة.",lambda r:isinstance(r["answer"],str) and _language_matches(r["answer"],"ar")))
        def streaming():
            previews=[]
            r=chat_turn("Explain neural networks in detail. Cover layers, weights, activation, training, and applications in 5 short paragraphs.",speed_mode="deep",on_preview=previews.append)
            answer=r.get("answer");require(isinstance(answer,str) and usable_answer(answer,"Explain neural networks."),"No complete answer")
            require(all(x in answer.lower() for x in ("layer","weight","activat","train")),"Missing requested concepts")
            require(len({p for p in previews if p})>=2,"No progressive visible output")
            require(r.get("first_preview_seconds") is not None,"No first visible token timing")
            return {"first_visible_seconds":r["first_preview_seconds"],"seconds":r["seconds"],"preview_updates":len(previews),"requests":r["requests"],"answer":answer}
        check("Deep streaming and answer coverage",streaming)
        def vision_doc():
            from PIL import Image
            from attachments import prepare_image
            from file_context import extract
            b=io.BytesIO();Image.new("RGB",(320,320),"red").save(b,format="PNG")
            image=prepare_image("red.png",b.getvalue())
            doc=extract("note.txt",b"Project label: Mars-42.")
            return ask("Identify the main image color and the project label from the attached text. Answer in English.",lambda r:"red" in str(r["answer"]).lower() and "mars-42" in str(r["answer"]).lower(),images=[image],documents=[doc])
        check("Real image and document Q&A",vision_doc)
        def scanned():
            from test_pdf_ocr import scanned_pdf
            from file_context import extract
            doc=extract("practice.pdf",scanned_pdf())
            require(bool(doc.ocr_pages),"OCR did not recover image page")
            return ask("Answer the multiple-choice question in the attached practice exam in English. Include the option and answer.",lambda r:bool(re.search(r"\bB\b",str(r["answer"]))) and "four" in str(r["answer"]).lower(),documents=[doc])
        check("Real scanned PDF to OCR to model",scanned)
        def cancel():
            job=Job({"kind":"chat","prompt":"Explain neural networks in detail with many examples.","history":[],"language":"en","speed":"deep","attachments":[]})
            try:
                end=time.monotonic()+90
                while time.monotonic()<end:
                    for ev in job.drain():
                        if ev["type"]=="error":raise RuntimeError(ev["message"])
                        if ev["type"]=="result":raise AssertionError("Finished before cancellation could be tested")
                        if ev["type"]=="preview" and ev["text"]:
                            start=time.monotonic();job.stop();job.process.wait(timeout=3)
                            require(not job.drain(),"Events remained after Stop")
                            return {"worker_stop_seconds":round(time.monotonic()-start,3),"worker_exit":job.process.returncode,"note":"Server-side GPU release not measured"}
                    time.sleep(.03)
                raise TimeoutError("No model preview before cancellation deadline")
            finally:job.stop()
        check("Live generation worker stop",cancel)
    def dictation():
        from dictation import transcribe
        with tempfile.TemporaryDirectory() as td:
            if args.dictation_wav:
                wav=args.dictation_wav
            else:
                require(shutil.which("say") and shutil.which("afconvert"),"Supply --dictation-wav WAV recording")
                aiff=Path(td)/"speech.aiff";wav=Path(td)/"speech.wav"
                subprocess.run(["say","-o",str(aiff),"Kistral local intelligence"],check=True,timeout=30)
                subprocess.run(["afconvert","-f","WAVE","-d","LEI16@16000",str(aiff),str(wav)],check=True,timeout=30)
            transcript=transcribe(wav.read_bytes(),"en")
            require("local" in transcript.lower() and "intelligence" in transcript.lower(),f"Unexpected transcript: {transcript}")
            return transcript
    if args.offline:pending("Actual Whisper transcription","Offline-only regression run")
    elif args.dictation_wav or platform.system()=="Darwin":check("Actual Whisper transcription",dictation)
    else:pending("Actual Whisper transcription","Provide --dictation-wav")
    if args.ui_checked and not args.offline:
        report["checks"].append({"name":"Manual browser checklist","status":"PASS","detail":"Operator attestation"})
    else:pending("Manual browser checklist","Follow FINAL_RELEASE.md; rerun with --ui-checked")
    report["status"]="FAIL" if any(x["status"]=="FAIL" for x in report["checks"]) else "PENDING" if any(x["status"]=="PENDING" for x in report["checks"]) else "PASS"
    path=Path(__file__).with_name("release_check_results.json")
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print(f"FINAL RELEASE GATE: {report['status']} — {path}",flush=True)
    return 0 if report["status"]=="PASS" else 1
if __name__=="__main__":sys.exit(main())
