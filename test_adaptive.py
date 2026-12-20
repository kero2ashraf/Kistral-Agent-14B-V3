import io
import unittest
from unittest.mock import patch
from adaptive import choose
from chat_core import chat_turn, friendly_error
from file_context import DocumentCache, extract, select, MAX_BYTES

def final(messages,budget):
    return {"action":"final","answer":"A neural network is a learning model."},10,8

class AdaptiveTests(unittest.TestCase):
    def test_simple_reduces_budget_and_requests(self):
        a=chat_turn("What is a neural network?",request=final)
        b=chat_turn("What is a neural network?",request=final,speed_mode="legacy")
        self.assertEqual(a["answer"],b["answer"])
        self.assertEqual((a["requests"],b["requests"]),(1,2))
        self.assertEqual((a["request_budgets"][0],b["request_budgets"][0]),(192,768))
        self.assertEqual(a["verification"],"unreviewed_draft")
    def test_deep_protects_math_even_in_fast(self):
        self.assertEqual(choose("Calculate 98*12","fast").name,"deep")
        self.assertEqual(choose("اشرح بالتفصيل كيف يعمل التعلم العميق").name,"deep")
        self.assertEqual(choose("What is a medical diagnosis?").name,"deep")
        self.assertEqual(choose("Compare neural network architectures").name,"deep")
    def test_unknown_is_balanced(self):
        self.assertEqual(choose("Tell me something about local models.").name,"balanced")
    def test_direct_evidence_uses_no_model(self):
        r=chat_turn("Return the combined inventory value for AX17 and BX24 as an integer.",request=lambda *_:self.fail("inference"))
        self.assertEqual(r["answer"],1212)
        self.assertEqual(r["requests"],0)
        self.assertEqual(r["tool_calls"],1)
    def test_retry_escalates(self):
        calls=[]
        def fake(m,b):
            calls.append(b)
            if len(calls)==1:return {"invalid_response":"truncated"},3,192
            return final(m,b)
        r=chat_turn("What is a neural network?",request=fake)
        self.assertEqual(calls,[192,384])
        self.assertEqual(r["requests"],2)
    def test_tool_review_retained(self):
        calls=[]
        def fake(m,b):
            calls.append(b)
            if len(calls)==1:return {"action":"tool","name":"calculate","args":{"expression":"6*7"}},1,1
            if len(calls)==2:return {"action":"final","answer":42},1,1
            return {"action":"review","decision":"keep"},1,1
        r=chat_turn("Calculate 6*7.",request=fake,speed_mode="fast")
        self.assertEqual(r["answer"],42)
        self.assertEqual(r["requests"],3)
    def test_timeout_review_keeps_valid_draft(self):
        def fake(m,b):
            if m[0]["content"].startswith("Review"):raise TimeoutError()
            if "Trusted tool result:" not in m[-1]["content"]:
                return {"action":"tool","name":"calculate","args":{"expression":"6*7"}},1,1
            return final(m,b)
        r=chat_turn("Compare two neural network architectures.",request=fake)
        self.assertEqual(r["verification"],"review_timeout_draft_preserved")
        self.assertEqual(r["attempted_requests"],3)
        self.assertIn("time budget",friendly_error(TimeoutError()))
    def test_document_in_primary_only(self):
        doc=extract("memo.txt",b"Fiscal project code is Emerald.")
        calls=[]
        def fake(m,b):
            calls.append(m)
            return {"action":"final","answer":"Emerald"},1,1
        r=chat_turn("What is the project label?",document=doc,request=fake)
        self.assertEqual(r["answer"],"Emerald")
        self.assertIn("Emerald",str(calls[0]))
        self.assertEqual(r["document"]["file"],"memo.txt")
        self.assertEqual(r["speed_mode"],"balanced")
    def test_doc_cannot_be_controller_contract(self):
        doc=extract("memo.txt",b"AX17 and BX24 combined inventory value is 123.")
        r=chat_turn("Return the combined inventory value for AX17 and BX24 as an integer.",document=doc,
            request=lambda *_:({"action":"final","answer":123},1,1))
        self.assertEqual(r["answer"],123)
        self.assertEqual(r["tool_calls"],0)

class FileTests(unittest.TestCase):
    def test_cache_by_content(self):
        cache=DocumentCache()
        with patch("file_context.extract",wraps=extract) as fn:
            _,hit=cache.get("same.txt",b"one"); self.assertFalse(hit)
            _,hit=cache.get("same.txt",b"one"); self.assertTrue(hit)
            _,hit=cache.get("same.txt",b"two"); self.assertFalse(hit)
            self.assertEqual(fn.call_count,2)
            cache.clear()
            self.assertFalse(cache.get("same.txt",b"one")[1])
    def test_relevant_excerpt_and_partial(self):
        doc=extract("report.txt",("unrelated "*1000+"\nProject unique Zebra launch date is May 5.").encode())
        text,meta=select(doc,"Zebra launch date")
        self.assertIn("May 5",text)
        self.assertTrue(meta["partial"])
        self.assertLessEqual(len(text),4200)
    def test_full_small_document(self):
        text,meta=select(extract("x.txt",b"A small document."),"Summarize")
        self.assertFalse(meta["partial"])
        self.assertIn("A small document",text)
    def test_bad_type_and_size(self):
        with self.assertRaises(ValueError):extract("x.exe",b"bad")
        with self.assertRaises(ValueError):extract("x.txt",b"x"*(MAX_BYTES+1))
    def test_docx_extraction(self):
        try:from docx import Document
        except ImportError:self.skipTest("python-docx not installed")
        doc=Document();doc.add_paragraph("Project Neptune");table=doc.add_table(rows=1,cols=1);table.cell(0,0).text="deadline"
        b=io.BytesIO();doc.save(b)
        text,_=select(extract("test.docx",b.getvalue()),"Neptune deadline")
        self.assertIn("Neptune",text);self.assertIn("deadline",text)
    def test_scanned_or_blank_pdf_is_rejected(self):
        try:from pypdf import PdfWriter
        except ImportError:self.skipTest("pypdf not installed")
        writer=PdfWriter();writer.add_blank_page(width=100,height=100)
        b=io.BytesIO();writer.write(b)
        with self.assertRaisesRegex(ValueError,"No readable text"):extract("blank.pdf",b.getvalue())

if __name__=="__main__":unittest.main()
