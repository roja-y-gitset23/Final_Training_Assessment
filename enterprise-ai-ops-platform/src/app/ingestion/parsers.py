import io
from pathlib import Path

import docx
import fitz
import pandas as pd
import pytesseract
from bs4 import BeautifulSoup
from PIL import Image


def parse_pdf(path: Path):
    with fitz.open(path) as pdf:
        for number, page in enumerate(pdf, 1):
            content = page.get_text().strip()
            if len(content) < 20:  # probably scanned, so use OCR
                image = page.get_pixmap(dpi=200).tobytes("png")
                content = pytesseract.image_to_string(Image.open(io.BytesIO(image)))
            yield f"page {number}", content


def parse_docx(path: Path):
    document = docx.Document(path)
    heading, lines = "start", []
    for p in document.paragraphs:
        if p.style.name.startswith("Heading"):
            if lines:
                yield heading, "\n".join(lines)
            heading, lines = p.text, [p.text]
        else:
            lines.append(p.text)
    yield heading, "\n".join(lines)
    for number, table in enumerate(document.tables, 1):
        rows = [" | ".join(c.text for c in row.cells) for row in table.rows]
        yield f"table {number}", "\n".join(rows)


def parse_excel(path: Path):
    for sheet, frame in pd.read_excel(path, sheet_name=None).items():
        yield f"sheet {sheet}", frame.to_csv(index=False)


def parse_csv(path: Path):
    yield "csv", pd.read_csv(path).to_csv(index=False)


def parse_html(path: Path):
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    yield "html", soup.get_text("\n", strip=True)


PARSERS = {
    ".pdf": parse_pdf,
    ".docx": parse_docx,
    ".xlsx": parse_excel,
    ".csv": parse_csv,
    ".html": parse_html,
}


def chunk(content: str, size: int = 800, overlap: int = 100):
    for start in range(0, len(content), size - overlap):
        if piece := content[start : start + size].strip():
            yield piece