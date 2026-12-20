"""One isolated generation, OCR or dictation job. NDJSON over local pipes."""
from dataclasses import asdict
import base64
import json
import sys
import time
from attachments import ImageAttachment, prepare_image, IMAGE_EXTENSIONS, MAX_IMAGES, MAX_DOCUMENTS
from file_context import Document, extract
from chat_core import chat_turn, friendly_error
from dictation import transcribe

def emit(kind,**fields):
    print(json.dumps({"type":kind,**fields},ensure_ascii=False),flush=True)

def run(payload):
    if payload.get("kind")=="dictation":
        text=transcribe(base64.b64decode(payload["audio"]),payload["language"],lambda m:emit("progress",message=m))
        emit("transcript",text=text)
        return
    docs=[];images=[];hits=0;start=time.monotonic()
    items=payload.get("attachments",[])
    if len(items)>MAX_IMAGES+MAX_DOCUMENTS:raise ValueError("Too many attachments.")
    for item in items:
        name=item["name"]
        is_image=name.rsplit(".",1)[-1].lower() in IMAGE_EXTENSIONS
        emit("progress",message="Reading "+name+" · OCR if needed")
        if item.get("cached") is not None:
            obj=(ImageAttachment if is_image else Document)(**item["cached"])
            hits+=1
        else:
            raw=base64.b64decode(item["data"])
            obj=prepare_image(name,raw) if is_image else extract(name,raw,ocr_mode=payload.get("ocr_mode","auto"))
            emit("cache",key=item["key"],value=asdict(obj),is_image=is_image)
        (images if is_image else docs).append(obj)
    if len(images)>MAX_IMAGES or len(docs)>MAX_DOCUMENTS:raise ValueError("Attach up to 3 images and 4 documents.")
    file_seconds=round(time.monotonic()-start,3)
    result=chat_turn(payload["prompt"],payload["history"],language_preference=payload["language"],
                     speed_mode=payload["speed"],documents=docs,images=images,
                     progress=lambda m:emit("progress",message=m),
                     on_preview=(lambda t:emit("preview",text=t)) if payload.get("stream",True) else None)
    if items:
        result["file_seconds"]=file_seconds
        result["file_cache_hits"]=hits
    emit("result",result=result)

if __name__=="__main__":
    try:run(json.loads(sys.stdin.readline()))
    except Exception as exc:
        import traceback
        traceback.print_exc(file=sys.stderr)
        emit("error",message=friendly_error(exc),error_type=type(exc).__name__,detail=traceback.format_exc())
