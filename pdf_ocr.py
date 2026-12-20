"""Bounded local PDF rasterization and OCR; no network or model requests."""
import io
import csv
from collections import OrderedDict
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

MAX_OCR_PAGES=24
MAX_OCR_SECONDS=90
PAGE_TIMEOUT=15
MAX_EDGE=2600
OCR_MODES=("auto","enhanced","force")

class OCRUnavailable(RuntimeError):pass
class OCRFailed(RuntimeError):pass

def ocr_language():
    return os.environ.get("KISTRAL_OCR_LANG","eng").strip() or "eng"

def informative_text(text):
    # Watermarks can make an image-only scan look like a text PDF.
    text=re.sub(r"(?i)scanned (?:with|by)\s*cam\s*scanner|cam\s*scanner|aou\s*egypt"," ",text)
    text=re.sub(r"(?im)^\s*(?:page\s*)?\d+\s*$"," ",text)
    return text.strip()

def needs_ocr(page,text):
    clean=informative_text(text)
    count=len(re.findall(r"\w+",clean))
    if not clean or count<=3:return True
    if count<=35:
        try:return len(page.images)>0
        except Exception:return False
    return False

def tesseract_path():
    found=shutil.which("tesseract")
    if found:return found
    for path in ("/opt/homebrew/bin/tesseract","/usr/local/bin/tesseract"):
        if Path(path).is_file() and os.access(path,os.X_OK):return path
    raise OCRUnavailable("Scanned PDF detected. Install Tesseract (Mac: brew install tesseract), then re-upload the PDF. Or upload page images.")

def decode_tsv(raw):
    """Recover words/lines and a weighted OCR confidence from Tesseract TSV."""
    groups=OrderedDict();weighted=total=0
    for row in csv.DictReader(io.StringIO(raw),delimiter="\t",quoting=csv.QUOTE_NONE):
        word=(row.get("text") or "").strip()
        try:confidence=float(row["conf"]);left=int(row["left"]);width=int(row["width"])
        except (KeyError,ValueError,TypeError):continue
        if not word or confidence<0:continue
        key=(row.get("block_num"),row.get("par_num"),row.get("line_num"))
        groups.setdefault(key,[]).append((left,width,word))
        weighted+=confidence*len(word);total+=len(word)
    lines=[];prev=None
    for key,words in groups.items():
        if prev is not None and prev[:2]!=key[:2]:lines.append("")
        pieces=[];right=None;unit=5
        for x,w,word in words:
            if right is not None:
                gap=max(1,min(12,round((x-right)/max(unit,1))))
                pieces.append(" "*gap)
            pieces.append(word);right=x+w;unit=max(1,w/max(len(word),1))
        lines.append("".join(pieces));prev=key
    return "\n".join(lines).strip(),round(weighted/total,1) if total else 0.0

class PDFOCR:
    def __init__(self,data,language=None,mode="auto"):
        if mode not in OCR_MODES:raise ValueError("Invalid OCR mode.")
        self.mode=mode
        self.last_confidence=None
        self.exe=tesseract_path()
        self.language=language or ocr_language()
        if not re.fullmatch(r"[A-Za-z0-9_]+(?:\+[A-Za-z0-9_]+)*",self.language):
            raise OCRUnavailable("Invalid KISTRAL_OCR_LANG; use eng or eng+ara.")
        try:import pypdfium2 as pdfium
        except ImportError as exc:
            raise OCRUnavailable("Scanned PDF detected. Install requirements-chat.txt for the PDF renderer.") from exc
        self.pdf=pdfium.PdfDocument(data)
        self.started=time.monotonic()
        self.attempted=0
    def close(self):self.pdf.close()
    def page(self,index):
        remaining=MAX_OCR_SECONDS-(time.monotonic()-self.started)
        if self.attempted>=MAX_OCR_PAGES or remaining<=0:
            raise OCRFailed("OCR page or time budget reached; split the PDF into smaller files.")
        self.attempted+=1
        def scan(enhanced=False):
            remaining=MAX_OCR_SECONDS-(time.monotonic()-self.started)
            if remaining<=0:raise OCRFailed("OCR time budget reached.")
            page=self.pdf[index]
            try:
                width,height=page.get_size()
                if width<=0 or height<=0:raise OCRFailed("Invalid PDF page size.")
                edge=3400 if enhanced else MAX_EDGE
                scale=min((300 if enhanced else 220)/72,edge/max(width,height))
                bitmap=page.render(scale=scale)
                try:
                    im=bitmap.to_pil().convert("RGB")
                    if enhanced:
                        from PIL import ImageOps,ImageFilter
                        im=ImageOps.autocontrast(ImageOps.grayscale(im),cutoff=1)
                        im=im.filter(ImageFilter.SHARPEN)
                    buf=io.BytesIO();im.save(buf,format="PNG")
                finally:bitmap.close()
            finally:page.close()
            remaining=MAX_OCR_SECONDS-(time.monotonic()-self.started)
            if remaining<=0:raise OCRFailed("OCR time budget reached.")
            try:
                proc=subprocess.run([self.exe,"stdin","stdout","-l",self.language,"--psm","6" if enhanced else "3","tsv"],
                                    input=buf.getvalue(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                    timeout=min(PAGE_TIMEOUT,remaining),check=False)
            except subprocess.TimeoutExpired as exc:raise OCRFailed("OCR page timed out.") from exc
            except OSError as exc:raise OCRUnavailable("Cannot start Tesseract.") from exc
            if proc.returncode:raise OCRFailed("Tesseract failed; check installed OCR languages.")
            return decode_tsv(proc.stdout.decode("utf-8","replace"))
        text,conf=scan()
        # Re-read low-confidence pages; Enhanced/Force also attempt an alternate layout.
        if self.mode in ("enhanced","force") or conf<85:
            try:
                alt,alt_conf=scan(True)
                a=len(informative_text(text));b=len(informative_text(alt))
                # Reward confidence and coverage, without mixing conflicting OCR readings.
                if b and (not a or alt_conf+min(15,10*b/max(a,1)) > conf+min(15,10*a/max(b,1))):
                    text,conf=alt,alt_conf
            except (OCRFailed,OCRUnavailable):pass
        self.last_confidence=conf
        return text
