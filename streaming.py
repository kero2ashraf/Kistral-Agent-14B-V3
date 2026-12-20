"""Decode Ollama NDJSON and preview only a top-level final string answer."""
import json
import time
from ollama_errors import raise_ollama_error

_DECODER = json.JSONDecoder()

def _partial_string(raw, start):
    """Decode a JSON string prefix without displaying incomplete escapes."""
    i=start+1
    safe=i
    while i<len(raw):
        ch=raw[i]
        if ch=='"':
            return json.loads(raw[start:i+1])
        if ch=='\\':
            if i+1>=len(raw):break
            if raw[i+1]=='u':
                if i+6>len(raw):break
                try:cp=int(raw[i+2:i+6],16)
                except ValueError:break
                if 0xD800<=cp<=0xDBFF:
                    if raw[i+6:i+8]!='\\u' or i+12>len(raw):break
                    try:low=int(raw[i+8:i+12],16)
                    except ValueError:break
                    if not 0xDC00<=low<=0xDFFF:break
                    i+=12
                elif 0xDC00<=cp<=0xDFFF:break
                else:i+=6
            else:
                if raw[i+1] not in '"\\/bfnrt':break
                i+=2
        elif ord(ch)<32:break
        else:i+=1
        safe=i
    try:return json.loads(raw[start:safe]+'"')
    except (ValueError,UnicodeError):return ""

def preview_answer(raw):
    """Never expose action/tool arguments, reviewer data or reasoning."""
    def ws(i):
        while i<len(raw) and raw[i].isspace():i+=1
        return i
    i=ws(0)
    if i>=len(raw) or raw[i]!='{':return None
    i=ws(i+1); action=None; answer=None
    while i<len(raw) and raw[i]!='}':
        try:key,end=_DECODER.raw_decode(raw,i)
        except ValueError:break
        if not isinstance(key,str):break
        i=ws(end)
        if i>=len(raw) or raw[i]!=':':break
        i=ws(i+1)
        if i>=len(raw):break
        try:value,end=_DECODER.raw_decode(raw,i)
        except ValueError:
            if action=="final" and key=="answer" and raw[i]=='"':
                return _partial_string(raw,i)
            break
        if key=="action":action=value
        if key=="answer" and isinstance(value,str):answer=value
        if action=="final" and answer is not None:return answer
        if action is not None and action!="final":return None
        i=ws(end)
        if i>=len(raw) or raw[i]!=',':break
        i=ws(i+1)
    return answer if action=="final" else None

def read_stream(response, on_preview, deadline):
    raw=""; last=""; final=None
    for line in response:
        if time.monotonic()>deadline:raise TimeoutError("Local streaming time budget reached.")
        if not line.strip():continue
        event=json.loads(line)
        if event.get("error"):raise_ollama_error(event["error"])
        chunk=event.get("message",{}).get("content","")
        if chunk:
            raw+=chunk
            if len(raw)>200_000:raise ValueError("Model stream exceeded safety limit.")
            preview=preview_answer(raw)
            if preview is not None and preview!=last:
                # Avoid emitting invalid surrogate characters.
                preview=preview.encode("utf-8","replace").decode("utf-8")
                if preview!=last:on_preview(preview);last=preview
        if event.get("done"):
            final=event;break
    if final is None:raise ConnectionError("Ollama stream ended before completion.")
    try:obj=json.loads(raw)
    except ValueError:obj={"invalid_response":"Invalid or incomplete model JSON"}
    if not isinstance(obj,dict):obj={"invalid_response":obj}
    if final.get("done_reason")=="length":obj={"invalid_response":"Generation reached token limit","truncated":True}
    return obj,final.get("prompt_eval_count",0),final.get("eval_count",0)
