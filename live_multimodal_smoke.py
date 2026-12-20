"""Optional small live local check, not a benchmark."""
import io
from PIL import Image
from attachments import prepare_image
from file_context import extract
from chat_core import chat_turn, model_status, answer_text

state, model=model_status()
if state!="ready":raise SystemExit(f"Ollama {state}: launch Ollama with {model} installed.")
buffer=io.BytesIO()
Image.new("RGB",(320,320),"red").save(buffer,format="PNG")
image=prepare_image("red.png",buffer.getvalue())
doc=extract("note.txt",b"The project label is Mars-42.")
last=""
def preview(text):
    global last
    if text.startswith(last):print(text[len(last):],end="",flush=True)
    else:print("\n[Draft reset]\n"+text,end="",flush=True)
    last=text
r=chat_turn("What is the main color of the image and the project label in the file? Answer in English.",images=[image],documents=[doc],on_preview=preview)
answer=answer_text(r["answer"])
print("\nFinal:",answer)
print("First preview seconds:",r.get("first_preview_seconds"),"Total seconds:",r["seconds"])
passed="red" in answer.casefold() and "mars-42" in answer.casefold()
print("Content check:", "PASS" if passed else "REVIEW")
if not passed:raise SystemExit(1)
