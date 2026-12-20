"""Kistral AI V3.2.0: local Streamlit chat."""
import re
import time
import base64
import hashlib
from collections import OrderedDict
from jobs import Job
import ollama_backend
from pdf_ocr import ocr_language
import streamlit as st
from file_context import EXTENSIONS
from attachments import IMAGE_EXTENSIONS, MAX_IMAGES, MAX_DOCUMENTS
from chat_core import answer_text, model_status, MAX_PROMPT
st.set_page_config(page_title="KISTRAL AI",page_icon="✦",layout="centered",initial_sidebar_state="expanded")
st.markdown("""
<style>
.stApp {background:radial-gradient(ellipse at top,#17202c 0%,#0b111c 48%,#080d15 100%);}
[data-testid="stSidebar"] {background:#101723;border-right:1px solid #28313f}
.block-container {max-width:850px;padding-top:2.4rem;padding-bottom:7rem}
.k-logo{display:inline-flex;align-items:center;justify-content:center;width:39px;height:39px;border-radius:11px;background:linear-gradient(145deg,#ffd578,#b87a21);color:#10131a;font-size:25px;font-weight:900;margin-right:10px}
.k-name{font-size:1.15rem;font-weight:750;letter-spacing:.14em;color:#f4f6fa}
.k-sub{color:#9ba8ba;font-size:.85rem;margin:10px 0 24px}
.hero-title{font-size:clamp(1.65rem,4vw,2.6rem);font-weight:750;letter-spacing:-.04em;line-height:1.15;margin-top:3rem}
.hero-title span{color:#f3bf62}
.hero-sub{color:#a9b4c4;font-size:1rem;margin:12px 0 28px;line-height:1.6}
[data-testid="stChatMessage"] {border:1px solid #273142;border-radius:14px;background:#111a27;padding:1rem;margin-bottom:.8rem}
[data-testid="stChatInput"] {border-radius:16px}
[data-testid="stChatMessage"] p {unicode-bidi:plaintext;}
.stButton button{border-radius:10px;border:1px solid #394352;background:#182230;text-align:left;min-height:46px}
.stButton button:hover{border-color:#e5b257;color:#ffc768}
[data-testid="stExpander"]{border-color:#303b4b}
</style>
""",unsafe_allow_html=True)
ss=st.session_state
defaults={"history":[],"attachment_cache":OrderedDict(),"file_key":0,"job":None,"jobmeta":None,
          "live_text":"","live_stage":"","last_notice":None,"last_prompt":"","dictation_text":"","audio_key":0}
for key,value in defaults.items():
    if key not in ss:ss[key]=value
if "status" not in ss:ss.status=model_status()

def reset_job():
    if ss.job is not None:ss.job.stop()
    ss.job=None;ss.jobmeta=None;ss.live_text="";ss.live_stage=""

busy=ss.job is not None
hosted_model=ollama_backend.is_hosted()
with st.sidebar:
    model_label = "HOSTED INFERENCE" if hosted_model else "LOCAL INTELLIGENCE"
    st.markdown(f'<div><span class="k-logo">K</span><span class="k-name">KISTRAL</span></div><div class="k-sub">V3.2.0 · {model_label}</div>',unsafe_allow_html=True)
    if st.button("＋ New conversation",use_container_width=True):
        reset_job();ss.history=[];ss.attachment_cache.clear();ss.last_notice=None;ss.last_prompt=""
        ss.file_key+=1;ss.audio_key+=1;ss.dictation_text="";st.rerun()
    st.divider()
    language=st.radio("Reply language / لغة الرد",["auto","en","ar"],format_func=lambda v:{"auto":"Auto","en":"English","ar":"العربية"}[v],horizontal=True,key="reply_language",disabled=busy)
    speed=st.radio("Response speed / سرعة الرد",["auto","fast","balanced","deep","legacy"],
                   format_func=lambda v:{"auto":"Auto (adaptive)","fast":"Fast","balanced":"Balanced","deep":"Deep","legacy":"Original (v3.1.2)"}[v],key="speed_mode",disabled=busy)
    ocr_mode=st.selectbox("PDF OCR quality",["auto","enhanced","force"],format_func=lambda x:{"auto":"Auto (confidence-based)","enhanced":"Enhanced (two passes)","force":"Force OCR (every page)"}[x],disabled=busy)
    if ocr_mode!="auto":st.caption("Higher quality settings may take longer.")
    uploads=st.file_uploader("Attach images or files",type=list(EXTENSIONS+IMAGE_EXTENSIONS),accept_multiple_files=True,key=f"file_{ss.file_key}",disabled=busy)
    if uploads:
        st.caption(f"{len(uploads)} attached · kept for follow-up questions")
        if st.button("Remove all attachments",use_container_width=True,disabled=busy):
            ss.attachment_cache.clear();ss.file_key+=1;st.rerun()
    st.caption("Up to 3 images and 4 documents, 10 MB each.")
    st.divider()
    state,model=ss.status
    st.caption("HOSTED MODEL" if hosted_model else "LOCAL MODEL");st.write(model)
    if state=="ready":st.success("Ollama connected")
    elif state=="missing":st.warning("Model unavailable on the selected backend")
    elif state=="unauthorized":st.warning("Ollama rejected the backend credentials")
    else:st.warning("Ollama offline")
    if st.button("Refresh connection",use_container_width=True,disabled=busy):
        ss.status=model_status();st.rerun()
    st.divider()
    show_trace=st.toggle("Show tool execution",value=False)
    stream_enabled=st.toggle("Stream answers live",value=True,disabled=busy)
    if hosted_model:
        st.caption("Prompts, images and relevant document excerpts are sent to the configured model server.")
    else:
        st.caption("Local inference · attachments and conversation stay in this session.")

def attachment_key(upload):
    return hashlib.sha256((upload.name+"|"+ocr_mode+"|"+ocr_language()).encode()+upload.getvalue()).hexdigest()

def start_chat(prompt):
    prompt=prompt.strip()
    if not prompt or len(prompt)>MAX_PROMPT:
        st.warning(f"Enter a question up to {MAX_PROMPT} characters.");return
    image_count=sum(u.name.rsplit(".",1)[-1].lower() in IMAGE_EXTENSIONS for u in uploads)
    if image_count>MAX_IMAGES or len(uploads)-image_count>MAX_DOCUMENTS:
        st.warning("Attach up to 3 images and 4 documents.");return
    items=[]
    for u in uploads:
        key=attachment_key(u);item={"name":u.name,"key":key}
        if key in ss.attachment_cache:
            item["cached"]=ss.attachment_cache[key]["value"]
            ss.attachment_cache.move_to_end(key)
        else:item["data"]=base64.b64encode(u.getvalue()).decode("ascii")
        items.append(item)
    user={"role":"user","content":prompt,"attachments":[u.name for u in uploads]}
    ss.job=Job({"kind":"chat","prompt":prompt,"history":[{"role":m["role"],"content":m["content"]} for m in ss.history],"language":language,"speed":speed,
                "ocr_mode":ocr_mode,"attachments":items,"stream":stream_enabled})
    ss.jobmeta={"kind":"chat","user":user}
    ss.live_text="";ss.live_stage="Preparing response…";ss.last_notice=None;ss.last_prompt=prompt
    st.rerun()

st.markdown('<div><span class="k-logo">K</span><span class="k-name">KISTRAL AI</span></div>',unsafe_allow_html=True)
st.caption("Agentic chat · V3.2.0")
examples=[("Calculate a result","Calculate 125 * 48 + 350."),
          ("Look up inventory","Use store lookup. Return the combined inventory value for AX17 and BX24 as an integer."),
          ("Explain a concept","Explain the difference between machine learning and deep learning."),
          ("تحدث بالعربية","اشرح لي ما هو الذكاء الاصطناعي الوكيل بمثال بسيط.")]
if not ss.history and not busy:
    st.markdown('<div class="hero-title">What can I <span>help you solve?</span></div>',unsafe_allow_html=True)
    cols=st.columns(2)
    for i,(label,q) in enumerate(examples):
        with cols[i%2]:
            if st.button(label,key=f"example{i}",use_container_width=True):start_chat(q)

def show_message(m):
    with st.chat_message(m["role"],avatar="🤖" if m["role"]=="assistant" else None):
        st.markdown(m["content"])
        for name in m.get("attachments",[]):st.caption("📎 "+name)
        result=m.get("result")
        if result:
            st.caption(f"{result['seconds']:.2f} s · {result['tool_calls']} tool calls · {result['requests']} model requests")
            st.caption(f"Mode: {result.get('speed_mode','')} · {result.get('verification','')}")
            if result.get("invalid_answers_rejected"):st.caption(f"Invalid drafts rejected: {result['invalid_answers_rejected']}")
            if result.get("recovery_events"):st.caption("Automatic repetition recovery")
            if result.get("first_preview_seconds") is not None:st.caption(f"First visible text: {result['first_preview_seconds']:.2f} s")
            for d in result.get("documents",[]):
                st.caption(f"Source: {d['file']} · {d['chunks_selected']}/{d['chunks_total']} extracted chunks")
                if d.get("ocr_pages"):st.caption("OCR pages: "+", ".join(map(str,d["ocr_pages"])))
                if d.get("ocr_quality"):st.caption("OCR engine confidence (not accuracy): "+", ".join(f"p{p}: {c:.0f}%" for p,c in d["ocr_quality"] if c is not None))
                if d.get("ocr_warning"):st.warning(d["ocr_warning"])
                if d.get("unreadable_pages"):st.warning("Unreadable/partial pages: "+", ".join(map(str,d["unreadable_pages"])))
                if d["partial"]:st.warning("Partial document coverage.")
            for img in result.get("images",[]):st.caption(f"Image: {img['name']} · {img['width']}×{img['height']}")
            if "file_seconds" in result:st.caption(f"Attachment preparation: {result['file_seconds']:.2f} s · {result.get('file_cache_hits',0)} cache hits")
            if show_trace:
                with st.expander("Execution details"):
                    st.json(result["trace"])
for message in ss.history:show_message(message)

@st.fragment(run_every=0.2)
def active_job():
    job=ss.job
    if job is None:return
    meta=ss.jobmeta
    for event in job.drain():
        kind=event.get("type")
        if kind=="progress":ss.live_stage=event["message"]
        elif kind=="preview":ss.live_text=event["text"]
        elif kind=="cache":
            ss.attachment_cache[event["key"]]={"value":event["value"],"is_image":event["is_image"]}
            ss.attachment_cache.move_to_end(event["key"])
            while len(ss.attachment_cache)>7:ss.attachment_cache.popitem(last=False)
        elif kind=="result":
            result=event["result"]
            if result.get("answer") is None:
                ss.last_notice={"status":"error","text":"No complete answer was generated. Retry with a narrower question."}
            else:
                ss.history=[*ss.history,meta["user"],{"role":"assistant","content":answer_text(result["answer"]),"result":result}]
            ss.job=None;ss.jobmeta=None;ss.live_text="";st.rerun()
        elif kind=="transcript":
            ss.dictation_text=event["text"]
            ss.job=None;ss.jobmeta=None;ss.live_text="";st.rerun()
        elif kind=="error":
            error_type = event.get("error_type", "")
            detail = event.get("detail")
            if detail:
                print(f"Kistral {meta['kind']} worker failed:\n{detail}", flush=True)
            message = event["message"]
            if meta["kind"] == "dictation" and error_type:
                message += f" [Dictation: {error_type}]"
            ss.last_notice={"status":"error","text":message}
            ss.job=None;ss.jobmeta=None;ss.live_text="";st.rerun()
    if meta["kind"]=="chat":show_message(meta["user"])
    with st.chat_message("assistant",avatar="🤖"):
        st.caption(ss.live_stage or "Working…")
        if ss.live_text:st.markdown(ss.live_text+" ▌")
        if st.button("■ Stop generating" if meta["kind"]=="chat" else "■ Stop transcription",key="cancel_worker",type="primary",use_container_width=True):
            partial=ss.live_text
            job.stop()
            ss.last_notice={"status":"stopped","text":"Stopped by user. Partial output was not saved.","partial":partial}
            ss.job=None;ss.jobmeta=None;ss.live_text="";st.rerun()

if busy:active_job()
else:
    if ss.last_notice:
        note=ss.last_notice
        if note["status"]=="error":st.error(note["text"])
        else:st.info(note["text"])
        if note.get("partial"):
            with st.expander("Stopped draft (not in conversation)"):st.markdown(note["partial"])
        if ss.last_prompt and st.button("↻ Retry last message"):start_chat(ss.last_prompt)
    if uploads:
        for u in uploads:
            cached=ss.attachment_cache.get(attachment_key(u))
            if cached and not cached["is_image"]:
                doc=cached["value"]
                with st.expander("Extracted text · "+u.name):
                    full="\n\n".join(f"[{label}]\n{content}" for label,content in doc["chunks"])
                    st.text_area("OCR/text preview",full[:16000],height=220,disabled=True,key="preview_"+attachment_key(u))
                    st.download_button("Download extracted text",full,file_name=u.name+".txt",mime="text/plain",key="download_"+attachment_key(u))
    with st.expander("🎙 Dictation / الإملاء الصوتي"):
        st.caption("The app server runs Whisper and processes the recording. First use may download the model weights.")
        speech_language=st.radio("Speech language",["auto","en","ar"],format_func=lambda x:{"auto":"Auto","en":"English","ar":"العربية"}[x],horizontal=True,key="speech_language")
        recording=st.audio_input("Record a message",key=f"audio_{ss.audio_key}")
        if st.button("Transcribe recording",disabled=recording is None,use_container_width=True):
            ss.job=Job({"kind":"dictation","audio":base64.b64encode(recording.getvalue()).decode("ascii"),"language":speech_language})
            ss.jobmeta={"kind":"dictation"};ss.live_stage="Preparing audio…";ss.live_text="";ss.last_notice=None;st.rerun()
        st.text_area("Edit dictated text before sending",key="dictation_text",height=100,max_chars=MAX_PROMPT)
        if st.button("Send dictated message",disabled=not ss.dictation_text.strip(),use_container_width=True):
            start_chat(ss.dictation_text)
prompt=st.chat_input("Message Kistral…",max_chars=MAX_PROMPT,disabled=busy)
if prompt and not busy:start_chat(prompt)
