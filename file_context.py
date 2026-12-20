"""Bounded, session-owned document extraction and lexical retrieval."""
from dataclasses import dataclass
from collections import OrderedDict
import hashlib
import io
import re
import zipfile
from pathlib import Path
from pdf_ocr import PDFOCR,OCRUnavailable,OCRFailed,informative_text,needs_ocr,ocr_language,OCR_MODES

MAX_BYTES = 10 * 1024 * 1024
MAX_TEXT = 500_000
MAX_CONTEXT = 4200
MAX_PAGES = 150
EXTENSIONS = ("txt", "md", "csv", "json", "py", "pdf", "docx")

@dataclass(frozen=True)
class Document:
    name: str
    chunks: tuple
    limited: bool = False
    ocr_pages: tuple = ()
    unreadable_pages: tuple = ()
    page_count: int = 0
    ocr_warning: str = ""
    ocr_quality: tuple = ()

def extract(name, data,ocr_mode="auto"):
    if ocr_mode not in OCR_MODES:raise ValueError("Invalid OCR mode.")
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Upload a non-empty file up to 10 MB.")
    ext = Path(name).suffix.lower().lstrip(".")
    if ext not in EXTENSIONS:
        raise ValueError("Unsupported type: " + ext)
    limited = False
    parts = []
    ocr_pages=[];unreadable_pages=[];page_count=0;ocr_warning="";ocr_quality=[]
    if ext == "pdf":
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("Encrypted PDF is not supported.")
        page_count=len(reader.pages)
        limited = page_count > MAX_PAGES
        ocr=None
        try:
            for i, page in enumerate(reader.pages[:MAX_PAGES], 1):
                try:
                    page_text=page.extract_text() or ""
                except Exception:
                    page_text=""
                if ocr_mode=="force" or needs_ocr(page,page_text):
                    try:
                        if ocr is None:ocr=PDFOCR(data,mode=ocr_mode)
                        recovered=ocr.page(i-1)
                        if informative_text(recovered) and (ocr_mode=="force" or len(informative_text(recovered))>len(informative_text(page_text))):
                            page_text=recovered
                            ocr_pages.append(i)
                            ocr_quality.append((i,ocr.last_confidence))
                        elif not informative_text(page_text) or len(informative_text(page_text).split())<=3:
                            page_text=""
                            unreadable_pages.append(i);limited=True
                    except (OCRUnavailable,OCRFailed) as exc:
                        ocr_warning=str(exc)
                        # Do not pass a watermark as if it were actual document content.
                        if not informative_text(page_text) or len(informative_text(page_text).split())<=3:page_text=""
                        unreadable_pages.append(i);limited=True
                    except Exception:
                        ocr_warning="PDF page could not be rendered for OCR."
                        if not informative_text(page_text) or len(informative_text(page_text).split())<=3:page_text=""
                        unreadable_pages.append(i);limited=True
                label=f"page {i}"+(" (OCR)" if i in ocr_pages else "")
                parts.append((label,page_text))
                if sum(len(t) for _,t in parts)>=MAX_TEXT:
                    limited=True
                    break
        finally:
            if ocr is not None:ocr.close()
    elif ext == "docx":
        # Reject disproportionate ZIP expansion before parsing.
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(x.file_size for x in z.infolist()) > 30 * MAX_BYTES:
                raise ValueError("Expanded document is too large.")
        from docx import Document as ReadDocx
        doc = ReadDocx(io.BytesIO(data))
        parts = [("paragraphs", "\n".join(x.text for x in doc.paragraphs))]
        parts.extend((f"table {i}", "\n".join(" | ".join(c.text for c in r.cells) for r in table.rows)) for i, table in enumerate(doc.tables, 1))
    else:
        parts = [("text", data.decode("utf-8-sig"))]
    chunks = []
    remaining = MAX_TEXT
    for section, value in parts:
        if len(value) > remaining:
            limited = True
        value = value[:remaining]
        remaining -= len(value)
        for start in range(0, len(value), 900):
            block = value[max(0, start-100):start+900].strip()
            if block:
                chunks.append((f"{section}, chars {max(0,start-100)+1}-{min(start+900,len(value))}", block))
        if not remaining:
            break
    if not chunks:
        raise ValueError("No readable text found. "+(ocr_warning or "OCR could not recover readable content; upload a clearer scan or page images."))
    return Document(Path(name).name,tuple(chunks),limited,tuple(ocr_pages),tuple(unreadable_pages),page_count,ocr_warning,tuple(ocr_quality))

class DocumentCache:
    """Keep at most four parsed documents in this chat session."""
    def __init__(self):
        self._items = OrderedDict()
    def get(self, name, data,ocr_mode="auto"):
        key = (name, hashlib.sha256(data).hexdigest(),ocr_language() if name.lower().endswith(".pdf") else "",ocr_mode)
        hit = key in self._items
        if not hit:
            self._items[key] = extract(name, data,ocr_mode=ocr_mode)
        self._items.move_to_end(key)
        while len(self._items) > 4:
            self._items.popitem(last=False)
        return self._items[key], hit
    def clear(self):
        self._items.clear()

def tokens(s):
    return re.findall(r"[\w]+", s.casefold())

def select(document, question, limit=MAX_CONTEXT):
    chunks = document.chunks
    query = set(tokens(question)) - {"the","a","is","of","in","and","what","file","this","to","من","في","عن","هذا","الملف"}
    global_request = bool(re.search(r"\b(summary|summari[sz]e|entire|whole|all pages|each page|overview|all (?:the )?(?:multiple.choice )?questions)\b|لخص|ملخص|كل|بالكامل",question,re.I))
    def score(item):
        return len(set(tokens(item[1])) & query)
    ranked = list(range(len(chunks)))
    if not global_request:
        ranked.sort(key=lambda i: score(chunks[i]), reverse=True)
    elif len(chunks)>4:
        # Sample across the document for a clearly identified partial overview.
        n=len(chunks)
        first=[0,n//3,2*n//3,n-1]
        ranked=first+[i for i in ranked if i not in first]
    picked=[]; used=0
    for i in ranked:
        label, block = chunks[i]
        entry=f"[{label}]\n{block}"
        if used+len(entry)+2 <= limit:
            picked.append((i,entry));used+=len(entry)+2
    picked.sort()
    return "\n\n".join(x[1] for x in picked), {"file":document.name,"chunks_selected":len(picked),"chunks_total":len(chunks),"partial":document.limited or len(picked)<len(chunks),"global_request":global_request,"ocr_pages":list(document.ocr_pages),"unreadable_pages":list(document.unreadable_pages),"page_count":document.page_count,"ocr_warning":document.ocr_warning,"ocr_quality":list(document.ocr_quality)}
