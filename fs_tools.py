import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from docx import Document
import pymupdf
from pypdf import PdfReader

logger = logging.getLogger(__name__)


def _iso_mtime(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()


def _extract_pdf_text(path: Path) -> tuple[str, int]:
    reader = PdfReader(str(path))
    page_count = len(reader.pages)
    content = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    if not content and page_count > 0:
        # Fall back to PyMuPDF for PDFs whose text streams pypdf cannot decode.
        with pymupdf.open(str(path)) as doc:
            page_count = len(doc)
            content = "\n".join(page.get_text("text") or "" for page in doc).strip()
    return content, page_count


def read_file(filepath: str) -> dict[str, Any]:
    """Read a PDF, TXT, or DOCX resume file and extract its text content and metadata.

    Args:
        filepath: Path to the resume file (e.g., 'resumes/resume_john_doe.pdf').

    Returns:
        Dictionary with status, extracted text content, and file metadata.
    """
    logger.info("Tool called: read_file(filepath=%r)", filepath)
    try:
        if not isinstance(filepath, str) or not filepath.strip():
            return {"status": "error", "error": "Filepath cannot be empty."}

        path = Path(filepath)
        if not path.exists() or not path.is_file():
            return {"status": "error", "error": f"File not found: {filepath}"}

        ext = path.suffix.lower()
        metadata: dict[str, Any] = {
            "file_name": path.name,
            "file_path": str(path),
            "extension": ext,
            "size_bytes": path.stat().st_size,
            "modified_date": _iso_mtime(path),
        }

        if ext == ".txt":
            content = path.read_text(encoding="utf-8", errors="replace")
        elif ext == ".pdf":
            content, page_count = _extract_pdf_text(path)
            metadata["page_count"] = page_count
        elif ext == ".docx":
            doc = Document(str(path))
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(
                        cell.text.strip() for cell in row.cells if cell.text.strip()
                    )
                    if row_text:
                        parts.append(row_text)
            content = "\n".join(parts)
        else:
            return {"status": "error", "error": f"Unsupported file format: {ext}"}

        return {
            "status": "success",
            "content": content.strip(),
            "metadata": metadata,
        }
    except Exception as exc:
        return {"status": "error", "error": f"Failed to read {filepath}: {exc}"}


def list_files(directory: str, extension: str | None = None) -> list[dict[str, Any]]:
    """List all files in a directory, optionally filtered by extension, with metadata.

    Args:
        directory: Directory path to scan (e.g., 'resumes').
        extension: Optional file extension filter (e.g., '.pdf', '.txt', '.docx').

    Returns:
        List of dictionaries containing file name, path, size_bytes, and modified_date.
    """
    logger.info("Tool called: list_files(directory=%r, extension=%r)", directory, extension)
    if not isinstance(directory, str) or not directory.strip():
        logger.warning("list_files called with empty directory.")
        return []

    dir_path = Path(directory)
    if not dir_path.exists() or not dir_path.is_dir():
        logger.warning("Directory not found: %s", directory)
        return []

    norm_ext = None
    if isinstance(extension, str) and extension.strip():
        clean_ext = extension.strip().lower()
        norm_ext = clean_ext if clean_ext.startswith(".") else f".{clean_ext}"

    results: list[dict[str, Any]] = []
    for entry in sorted(dir_path.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file() or entry.name.startswith("."):
            continue
        if norm_ext and entry.suffix.lower() != norm_ext:
            continue
        results.append({
            "name": entry.name,
            "path": str(entry),
            "size_bytes": entry.stat().st_size,
            "modified_date": _iso_mtime(entry),
        })
    return results


def write_file(filepath: str, content: str) -> dict[str, Any]:
    """Write text content to a file, creating parent directories if needed.

    Args:
        filepath: Destination file path (e.g., 'output/john_doe_summary.md').
        content: Text content to write to the file.

    Returns:
        Dictionary indicating success/failure status, filepath, and bytes written.
    """
    logger.info("Tool called: write_file(filepath=%r)", filepath)
    try:
        if not isinstance(filepath, str) or not filepath.strip():
            return {"status": "error", "error": "Filepath cannot be empty."}
        if not isinstance(content, str):
            return {"status": "error", "error": "Content must be a string."}

        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        bytes_written = path.write_bytes(content.encode("utf-8"))
        return {
            "status": "success",
            "filepath": str(path),
            "bytes_written": bytes_written,
        }
    except Exception as exc:
        return {"status": "error", "error": f"Failed to write {filepath}: {exc}"}


def search_in_file(filepath: str, keyword: str) -> dict[str, Any]:
    """Perform a case-insensitive keyword search in a file and return matches with context.

    Args:
        filepath: Path to the file to search.
        keyword: Keyword or phrase to search for (case-insensitive).

    Returns:
        Dictionary with match count and surrounding text snippets for each match.
    """
    logger.info("Tool called: search_in_file(filepath=%r, keyword=%r)", filepath, keyword)
    if not isinstance(keyword, str) or not keyword.strip():
        return {"status": "error", "error": "Keyword cannot be empty."}

    file_res = read_file(filepath)
    if file_res["status"] != "success":
        return file_res

    text = file_res["content"]
    window = 80
    matches = []
    for match in re.finditer(re.escape(keyword), text, re.IGNORECASE):
        start = max(0, match.start() - window)
        end = min(len(text), match.end() + window)
        snippet = text[start:end].replace("\n", " ")
        matches.append({
            "matched_text": match.group(0),
            "context": f"...{snippet}...",
        })

    return {
        "status": "success",
        "filepath": filepath,
        "keyword": keyword,
        "match_count": len(matches),
        "matches": matches,
    }