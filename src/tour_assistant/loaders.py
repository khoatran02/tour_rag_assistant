"""Turn raw files (docx / pdf / txt / md) into plain text, recording load problems."""
from __future__ import annotations

import hashlib
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

from .textnorm import repair_mojibake

SUPPORTED = {".docx", ".pdf", ".txt", ".md", ".doc"}


@dataclass
class RawDoc:
    path: str          # relative to the raw dir
    kind: str
    text: str
    sha256: str
    issues: list[str] = field(default_factory=list)


def _docx_text(path: Path) -> str:
    doc = Document(str(path))
    lines: list[str] = []
    body = doc.element.body
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            t = Paragraph(child, doc).text.strip()
            if t:
                lines.append(t)
        elif tag == "tbl":
            for row in Table(child, doc).rows:
                cells = [c.text.strip() for c in row.cells]
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def _pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join((p.extract_text() or "") for p in reader.pages).strip()


def _legacy_doc_text(path: Path) -> str:
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["soffice", "--headless", "--convert-to", "docx", "--outdir", td, str(path)],
                       check=True, capture_output=True, timeout=180)
        return _docx_text(Path(td) / (path.stem + ".docx"))


def load(path: Path, root: Path) -> RawDoc:
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    kind = path.suffix.lower().lstrip(".")
    issues: list[str] = []
    try:
        if kind == "docx":
            text = _docx_text(path)
        elif kind == "pdf":
            text = _pdf_text(path)
            if len(text) < 20:
                issues.append("PDF không có lớp text (nhiều khả năng là bản scan) – cần OCR hoặc xin bản gốc.")
        elif kind == "doc":
            text = _legacy_doc_text(path)
        else:
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = data.decode("cp1258", errors="replace")
                issues.append("File text không phải UTF-8, đã đọc bằng cp1258.")
    except Exception as e:  # corrupted / password-protected file
        text = ""
        issues.append(f"Không đọc được file: {type(e).__name__}: {e}")

    text, repaired = repair_mojibake(text)
    if repaired:
        issues.append("Văn bản bị lỗi mã hóa (UTF-8 đọc nhầm cp1252) – đã tự động sửa, cần kiểm tra lại bản gốc.")
    return RawDoc(str(path.relative_to(root)), kind, text, sha, issues)


def load_dir(root: Path) -> list[RawDoc]:
    files = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED)
    return [load(p, root) for p in files]
