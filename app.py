import os
import re
import time
from pathlib import Path

from flask import Flask, jsonify, request
from werkzeug.utils import secure_filename

from engine import Library, answer, split

ROOT = Path(__file__).parent


def create_app(path=None):
    app = Flask(__name__, static_folder="web", static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = 6_000_000
    lib = Library(path or os.getenv("ATLAS_DB", "library.sqlite"), os.getenv("EMBED_MODEL", ""))
    app.extensions['library'] = lib
    chat = os.getenv("CHAT_MODEL", "")

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.errorhandler(413)
    def large(_):
        return jsonify(error="Request exceeds 6 MB"), 413

    @app.errorhandler(Exception)
    def error(exc):
        from werkzeug.exceptions import HTTPException
        if isinstance(exc, HTTPException):
            return jsonify(error=exc.description), exc.code
        app.logger.exception("Request failed")
        return jsonify(error="Operation failed. Check the server logs and configured models."), 500

    @app.before_request
    def guard():
        if request.method != "GET" and request.headers.get("X-Atlas") != "1":
            return jsonify(error="Missing X-Atlas header"), 403

    @app.get("/api/library")
    def library():
        with lib.lock:
            names = [r[0] for r in lib.db.execute("SELECT name FROM docs ORDER BY name")]
            return jsonify(files=names, chunks=len(lib.index.items),
                           vector=lib.index.model or "Character TF-IDF", chat=chat or "Extractive")

    @app.post("/api/sample")
    def sample():
        files = [(p.name, p.read_text(encoding="utf-8-sig")) for p in (ROOT / "sample").glob("*.md")]
        with lib.lock:
            existing = {r[0] for r in lib.db.execute("SELECT name FROM docs")}
            lib.update([f for f in files if f[0] not in existing])
        return library()

    @app.post("/api/files")
    def upload():
        file = request.files.get("file")
        name = secure_filename(file.filename or "") if file else ""
        if not name.lower().endswith((".md", ".txt", ".pdf")):
            return jsonify(error="Choose a PDF, Markdown or text file"), 400
        try:
            if name.lower().endswith(".pdf"):
                from pypdf import PdfReader
                try:
                    reader = PdfReader(file.stream)
                    if reader.is_encrypted or len(reader.pages) > 80:
                        return jsonify(error="Use an unlocked PDF with up to 80 pages"), 400
                    pages = []
                    for number, page in enumerate(reader.pages, 1):
                        raw = page.extract_text() or ""
                        # Separate short display headings from the following prose.
                        raw = re.sub(r"(?m)^([^\n.!?]{1,45})\n(?=[A-Z][a-z])", r"\1. \n", raw)
                        text = " ".join(raw.split())
                        if text:
                            pages.append(f"# Page {number}\n{text}")
                    body = "\n".join(pages)
                except Exception:
                    return jsonify(error="Cannot read this PDF. Try exporting a text PDF."), 400
            else:
                body = file.read().decode("utf-8-sig")
            if len(body) > 250000:
                return jsonify(error="Limit each document to 250,000 characters"), 400
        except UnicodeError:
            return jsonify(error="Use UTF-8 encoding"), 400
        if not next(split(body), None) or "\x00" in body:
            return jsonify(error="No readable text. Scanned PDFs need OCR first."), 400
        with lib.lock:
            if lib.db.execute("SELECT 1 FROM docs WHERE name=?", (name,)).fetchone():
                return jsonify(error="Name already exists. Remove the old file first."), 409
            lib.update([(name, body)])
        return library()

    @app.delete("/api/files/<name>")
    def delete(name):
        lib.update(remove=name)
        return library()

    @app.post("/api/ask")
    def ask():
        data = request.get_json()
        q = data.get("question") if isinstance(data, dict) else None
        if not isinstance(q, str) or not 1 <= len(q.strip()) <= 600:
            return jsonify(error="Enter a question of 1–600 characters"), 400
        start = time.perf_counter()
        from resume_summary import resume_summary
        summary = resume_summary(q, lib)
        if summary:
            return jsonify(**summary, ms=round((time.perf_counter()-start)*1000, 1))
        previous = data.get("previous", "")
        if isinstance(previous, str) and previous.strip():
            q = q + " (previous topic: " + previous[:180] + ")"
        hits = lib.retrieve(q)
        try:
            result = answer(q, hits, chat)
        except (IndexError, OSError, ValueError, KeyError, TypeError, AttributeError):
            result = answer(q, hits, "")
            result["warning"] = "Chat model unavailable or invalid response. Showing excerpts."
        return jsonify(**result, hits=hits, ms=round((time.perf_counter()-start)*1000, 1))

    return app


if __name__ == "__main__":
    create_app().run(port=5050)
