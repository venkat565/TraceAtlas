import io
import unittest
from unittest.mock import patch

from app import create_app
from engine import Library, answer, split


class Tests(unittest.TestCase):
    def setUp(self):
        self.client = create_app(":memory:").test_client()
        self.addCleanup(self.client.application.extensions['library'].db.close)
        self.client.environ_base["HTTP_X_ATLAS"] = "1"

    def test_demo(self):
        with self.client.get("/") as response:
            self.assertEqual(response.status_code, 200)
        for _ in range(2):
            self.assertEqual(self.client.post("/api/sample").json["chunks"], 8)
        data = self.client.post("/api/ask", json={"question": "How long are audit logs kept?"}).json
        self.assertIn("180 days", data["answer"])
        self.assertEqual(data["hits"][0]["source"], "access.md")
        self.assertIn("[1]", data["answer"])

    def test_files(self):
        for status in (200, 409):
            r = self.client.post("/api/files", data={"file": (io.BytesIO(b"Green tea"), "../tea.txt")})
            self.assertEqual(r.status_code, status)
        self.assertEqual(self.client.get("/api/library").json["files"], ["tea.txt"])
        self.assertEqual(self.client.delete("/api/files/tea.txt").json["chunks"], 0)

    def test_invalid(self):
        for file in [(b"", "x.md"), (b"hi", "x.exe"), (b"\xff", "x.txt")]:
            self.assertEqual(self.client.post("/api/files", data={"file": (io.BytesIO(file[0]), file[1])}).status_code, 400)
        self.assertEqual(self.client.post("/api/ask", json={"question": " "}).status_code, 400)

    def test_unknown(self):
        self.client.post("/api/sample")
        self.assertEqual(self.client.post("/api/ask", json={"question": "pizza?"}).json["mode"], "abstain")

    def test_overlap(self):
        chunks = list(split("# Title\n" + " ".join(map(str, range(200)))))
        self.assertEqual(chunks[1][1].split()[0], "145")
        self.assertEqual(chunks[0][1].split()[-35:], chunks[1][1].split()[:35])

    @patch("engine.ollama")
    def test_citations(self, mock):
        for num, mode in [(1, "generated"), (9, "extractive")]:
            mock.return_value = {"message": {"content": '{"claims":[{"text":"Tea","id":%d}]}' % num}}
            self.assertEqual(answer("tea", [{"text":"Tea"}], "model")["mode"], mode)

    @patch("engine.ollama")
    def test_dense(self, mock):
        mock.side_effect = [{"embeddings": [[1,0],[0,1]]}, {"embeddings": [[0,1]]}]
        lib = Library(":memory:", "model")
        self.addCleanup(lib.db.close)
        lib.update([("a", "apple"), ("b", "car")])
        self.assertEqual(lib.index.search("vehicle")[0]["source"], "b")

    @patch("engine.embed", side_effect=OSError)
    def test_embedding_fallback(self, _):
        lib = Library(":memory:", "offline")
        self.addCleanup(lib.db.close)
        lib.update([("x", "hello")])
        self.assertFalse(lib.index.model)
        self.assertTrue(lib.retrieve("hello"))

    def test_pdf_questions(self):
        from pathlib import Path
        for name in ("Shipping", "Returns", "Rewards"):
            with Path("demo", name+".pdf").open("rb") as f:
                self.assertEqual(self.client.post("/api/files", data={"file":(f,name+".pdf")}).status_code,200)
        for q, expected in [
            ("How long does standard delivery take?", "4 to 6"),
            ("How much does express shipping cost?", "$14"),
            ("When do parcel tracking links arrive?", "2 hours"),
            ("When does the return window close?", "30 days"),
            ("How long does refund processing take?", "5 business days"),
            ("When should I report damaged items?", "48 hours"),
            ("How many points do members earn per dollar?", "3 points"),
            ("How many points does voucher redemption require?", "600 points"),
            ("How much spending qualifies for Gold membership?", "$800")]:
            with self.subTest(q=q):
                d=self.client.post("/api/ask",json={"question":q}).json
                self.assertIn(expected,d["answer"])
                self.assertEqual(d["hits"][0]["section"],"Page 1")
        d=self.client.post("/api/ask",json={"question":"How much does it cost?", "previous":"Express shipping"}).json
        self.assertIn("$14",d["answer"])

    def test_duplicate_pages(self):
        from pypdf import PdfWriter
        writer=PdfWriter()
        writer.add_blank_page(width=300,height=400)
        writer.append("demo/Shipping.pdf")
        stream=io.BytesIO()
        writer.write(stream)
        stream.seek(0)
        self.client.post("/api/files",data={"file":(stream,"test.pdf")})
        d=self.client.post("/api/ask",json={"question":"Express shipping"}).json
        self.assertEqual(d["hits"][0]["section"],"Page 2")

    @patch("app.answer", side_effect=[OSError(), dict(answer="excerpt",mode="extractive")])
    def test_chat_outage(self, mock):
        self.client.post("/api/sample")
        d=self.client.post("/api/ask",json={"question":"audit logs"}).json
        self.assertIn("warning",d)
