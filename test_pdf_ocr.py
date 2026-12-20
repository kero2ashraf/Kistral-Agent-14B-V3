import io
import shutil
import unittest
from unittest.mock import patch
from file_context import extract,select,DocumentCache
from pdf_ocr import OCRUnavailable, informative_text, needs_ocr
from chat_core import chat_turn

def native_pdf(text,width=595,height=842):
    from pypdf import PdfWriter
    from pypdf.generic import NameObject,DictionaryObject,DecodedStreamObject
    writer=PdfWriter();page=writer.add_blank_page(width=width,height=height)
    font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
    page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
    stream=DecodedStreamObject()
    stream.set_data(("BT /F1 12 Tf 20 20 Td ("+text+") Tj ET").encode())
    page[NameObject("/Contents")]=writer._add_object(stream)
    buf=io.BytesIO();writer.write(buf);return buf.getvalue()

def scanned_pdf():
    from PIL import Image, ImageDraw, ImageFont
    from pypdf import PdfReader,PdfWriter
    img=Image.new("RGB",(1240,1754),"white");draw=ImageDraw.Draw(img)
    try:font=ImageFont.truetype("DejaVuSans.ttf",42)
    except OSError:
        try:font=ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf",42)
        except OSError:font=ImageFont.load_default(size=42)
    text="PRACTICE EXAM\n\n1. Which number equals two plus two?\nA. Three\nB. Four\nC. Five\nD. Six"
    draw.multiline_text((80,150),text,font=font,fill="black",spacing=30)
    src=io.BytesIO();img.save(src,format="PDF",resolution=150);src.seek(0)
    reader=PdfReader(src);writer=PdfWriter();page=writer.add_page(reader.pages[0])
    overlay=native_pdf("CamScanner AOU EGYPT",float(page.mediabox.width),float(page.mediabox.height))
    page.merge_page(PdfReader(io.BytesIO(overlay)).pages[0])
    out=io.BytesIO();writer.write(out)
    return out.getvalue()
class OCRTests(unittest.TestCase):
    def test_watermark_is_not_content(self):
        self.assertEqual(informative_text("CamScanner AOU EGYPT"),"")
    def test_missing_ocr_actionable(self):
        src=scanned_pdf()
        with patch("file_context.PDFOCR",side_effect=OCRUnavailable("Install Tesseract")):
            with self.assertRaisesRegex(ValueError,"Install Tesseract"):extract("scan.pdf",src)
    @unittest.skipUnless(shutil.which("tesseract"),"Tesseract binary unavailable")
    def test_actual_raster_pdf_recognition_and_cache(self):
        cache=DocumentCache();data=scanned_pdf()
        doc,hit=cache.get("practice.pdf",data)
        self.assertFalse(hit)
        self.assertEqual(doc.ocr_pages,(1,))
        text,meta=select(doc,"Answer all questions")
        self.assertIn("Four",text)
        self.assertIn("two plus two",text)
        self.assertEqual(meta["ocr_pages"],[1])
        self.assertFalse(meta["partial"])
        self.assertTrue(cache.get("practice.pdf",data)[1])
        def fake(m,b):
            self.assertIn("two plus two",str(m))
            return {"action":"final","answer":"B. Four"},1,1
        r=chat_turn("Answer the question in English.",document=doc,request=fake)
        self.assertEqual(r["answer"],"B. Four")
        self.assertEqual(r["document"]["ocr_pages"],[1])
    def test_native_text_not_ocr(self):
        data=native_pdf("This is a native text document with an actual readable question and options.")
        with patch("file_context.PDFOCR",side_effect=AssertionError("unnecessary OCR")):
            doc=extract("native.pdf",data)
        self.assertFalse(doc.ocr_pages)
        self.assertIn("native text document",str(doc.chunks))
if __name__=="__main__":unittest.main()
