"""Read .docx / .pdf / .txt into plain text, one paragraph per line."""
import io
from pathlib import Path


def _decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")  # typical Windows Notepad / Word "save as text"


def read_bytes(data: bytes, filename: str) -> str:
    if not data.strip():
        raise ValueError("The file is empty.")
    ext = Path(filename).suffix.lower()
    try:
        text = _read(data, ext)
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"Could not open this {ext or 'file'} file. It may be corrupted or password protected.") from e
    if not text.strip():
        raise ValueError("No text was found in this file.")
    return text


def _read(data: bytes, ext: str) -> str:
    if ext == ".docx":
        import docx
        d = docx.Document(io.BytesIO(data))
        lines = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                cells = [c.text.strip() for c in row.cells]
                lines.append(" ".join(c for c in cells if c))
        return "\n".join(lines)
    if ext == ".pdf":
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            text = "\n".join((p.extract_text() or "") for p in pdf.pages)
        if not text.strip():
            raise ValueError("This PDF has no readable text (it may be a scan).")
        return text
    if ext in (".txt", ".md", ""):
        return _decode(data)
    raise ValueError(f"Unsupported file type: {ext or 'unknown'}. Use .docx, .pdf or .txt.")


def read_file(path: str) -> str:
    return read_bytes(Path(path).read_bytes(), path)
