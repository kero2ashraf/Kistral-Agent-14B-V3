"""Run a persistent, local Kistral conversation in the terminal."""
import json
from pathlib import Path
from file_context import DocumentCache, MAX_BYTES
from adaptive import MODES
from attachments import ImageCache, MAX_IMAGES, MAX_DOCUMENTS, MAX_IMAGE_BYTES
from chat_core import chat_turn, answer_text, friendly_error, model_status

def main():
    state, model=model_status()
    print(f"\nKISTRAL AI  |  V3.1.7  |  {model}")
    print("Local AI chat. /clear = new conversation, /trace = toggle tools, /lang auto|en|ar = reply language, /speed auto|fast|balanced|deep|legacy, /file PATH, /image PATH, /unfile, /stream, /exit = quit")
    if state!="ready":
        print(f"Ollama status: {state}. Start Ollama and pull {model} if needed.")
    history=[]; show_trace=False; language="auto"; speed="auto"; documents=[]; images=[]; cache=DocumentCache(); image_cache=ImageCache(); stream=True
    while True:
        try:
            prompt=input("\nYou > ").strip()
        except (KeyboardInterrupt,EOFError):
            print("\nGoodbye.");break
        if not prompt:continue
        if prompt.lower() in ("/exit","/quit"):break
        if prompt.lower()=="/clear":
            history.clear(); cache.clear(); image_cache.clear(); documents.clear(); images.clear(); print("Conversation cleared.");continue
        if prompt.lower()=="/trace":
            show_trace=not show_trace; print("Tool trace:", "on" if show_trace else "off");continue
        if prompt.lower().startswith("/lang"):
            parts=prompt.lower().split()
            if len(parts)==2 and parts[1] in ("auto","en","ar"):
                language=parts[1];print("Reply language:",language)
            else:print("Usage: /lang auto|en|ar")
            continue
        if prompt.lower().startswith("/speed"):
            parts=prompt.lower().split()
            if len(parts)==2 and parts[1] in MODES:
                speed=parts[1];print("Response speed:",speed)
            else:print("Usage: /speed auto|fast|balanced|deep|legacy")
            continue
        if prompt.lower()=="/unfile":
            documents.clear();images.clear();cache.clear();image_cache.clear();print("Attachments removed.");continue
        if prompt.lower()=="/stream":
            stream=not stream;print("Streaming:",stream);continue
        if prompt.lower().startswith("/image "):
            try:
                if len(images)>=MAX_IMAGES:raise ValueError("Maximum 3 images.")
                path=Path(prompt[7:].strip().strip('"')).expanduser()
                if path.stat().st_size>MAX_IMAGE_BYTES:raise ValueError("Image exceeds 10 MB.")
                item,hit=image_cache.get(path.name,path.read_bytes())
                images.append(item);print("Attached image:",item.name)
            except Exception as exc:print("Cannot attach image:",friendly_error(exc))
            continue
        if prompt.lower().startswith("/file "):
            try:
                path=Path(prompt[6:].strip().strip('"')).expanduser()
                if path.stat().st_size>MAX_BYTES:raise ValueError("File exceeds 10 MB.")
                if len(documents)>=MAX_DOCUMENTS:raise ValueError("Maximum 4 documents.")
                item,hit=cache.get(path.name,path.read_bytes());documents.append(item)
                print("Attached:",item.name,"(cached)" if hit else "(indexed)")
                if item.ocr_pages:print("OCR pages:",item.ocr_pages)
                if item.ocr_warning:print(item.ocr_warning)
            except (ValueError,OSError) as exc:print("Cannot attach:",exc)
            except Exception as exc:print("Cannot extract document:",type(exc).__name__)
            continue
        last_preview=""
        def show_preview(value):
            nonlocal last_preview
            if value.startswith(last_preview):
                if value and not last_preview:print("\nKISTRAL (draft) > ",end="",flush=True)
                print(value[len(last_preview):],end="",flush=True)
            else:
                print("\n[Draft reset]",flush=True)
                if value:print("KISTRAL (draft) > "+value,end="",flush=True)
            last_preview=value
        try:
            result=chat_turn(prompt,history,language_preference=language,speed_mode=speed,
                             documents=documents,images=images,on_preview=show_preview if stream else None,
                             progress=lambda message:print("\n…",message,flush=True))
            answer=answer_text(result["answer"])
            if last_preview.strip()==answer.strip():print("\n[Final]",flush=True)
            else:print("\nKISTRAL > "+answer)
            print(f"[{result['seconds']:.2f}s · {result['speed_mode']} · {result['requests']} model requests]")
            for d in result.get("documents",[]):
                print(f"Source: {d['file']}, {d['chunks_selected']}/{d['chunks_total']} chunks" + (" (partial coverage)" if d["partial"] else ""))
            if result["answer"] is not None:
                history.extend([{"role":"user","content":prompt},{"role":"assistant","content":answer}])
            if show_trace:
                print(json.dumps({k:result[k] for k in ("verification","seconds","requests","tool_calls","trace")},ensure_ascii=False,indent=2))
        except KeyboardInterrupt:
            print("\nRequest interrupted.")
        except Exception as exc:
            print(f"\nError: {friendly_error(exc)}")
if __name__=="__main__":
    main()
