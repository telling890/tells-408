from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from .database import ROOT_DIR


BOOK_DIR = ROOT_DIR / "book"

SUBJECT_KEYWORDS = {
    "数据结构": "data-structure",
    "计算机组成原理": "computer-organization",
    "组成原理": "computer-organization",
    "操作系统": "operating-system",
    "计算机网络": "computer-network",
    "网络": "computer-network",
}


def index_books(conn: sqlite3.Connection, book_dir: Path = BOOK_DIR) -> dict[str, int]:
    book_dir.mkdir(parents=True, exist_ok=True)
    pdf_files = sorted(book_dir.glob("*.pdf"))
    imported = 0
    bookmark_total = 0

    for sort_order, pdf_path in enumerate(pdf_files, start=1):
        info = _read_pdf_info(pdf_path)
        subject_id = _match_subject_id(conn, pdf_path.name)
        relative_path = pdf_path.relative_to(ROOT_DIR).as_posix()
        fingerprint = _fingerprint(pdf_path)

        existing = conn.execute(
            "SELECT id, fingerprint FROM books WHERE relative_path = ?",
            (relative_path,),
        ).fetchone()

        if existing:
            book_id = existing["id"]
            conn.execute(
                """
                UPDATE books
                SET subject_id = ?, title = ?, filename = ?, file_size = ?,
                    page_count = ?, bookmark_count = ?, fingerprint = ?,
                    sort_order = ?, indexed_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    subject_id,
                    pdf_path.stem,
                    pdf_path.name,
                    pdf_path.stat().st_size,
                    info["page_count"],
                    len(info["bookmarks"]),
                    fingerprint,
                    sort_order,
                    book_id,
                ),
            )
            conn.execute("DELETE FROM book_bookmarks WHERE book_id = ?", (book_id,))
        else:
            cursor = conn.execute(
                """
                INSERT INTO books
                    (subject_id, title, filename, relative_path, file_size, page_count,
                     bookmark_count, fingerprint, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    subject_id,
                    pdf_path.stem,
                    pdf_path.name,
                    relative_path,
                    pdf_path.stat().st_size,
                    info["page_count"],
                    len(info["bookmarks"]),
                    fingerprint,
                    sort_order,
                ),
            )
            book_id = cursor.lastrowid

        conn.executemany(
            """
            INSERT INTO book_bookmarks
                (book_id, title, page_number, level, parent_path, sort_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    book_id,
                    bookmark["title"],
                    bookmark["page_number"],
                    bookmark["level"],
                    bookmark["parent_path"],
                    index,
                )
                for index, bookmark in enumerate(info["bookmarks"], start=1)
            ],
        )
        imported += 1
        bookmark_total += len(info["bookmarks"])

    return {"books": imported, "bookmarks": bookmark_total}


def _match_subject_id(conn: sqlite3.Connection, filename: str) -> int | None:
    for keyword, slug in SUBJECT_KEYWORDS.items():
        if keyword in filename:
            row = conn.execute("SELECT id FROM subjects WHERE slug = ?", (slug,)).fetchone()
            return row["id"] if row else None
    return None


def _read_pdf_info(pdf_path: Path) -> dict[str, Any]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("缺少 pypdf 依赖，请先安装 requirements.txt") from exc

    reader = PdfReader(str(pdf_path), strict=False)
    return {
        "page_count": len(reader.pages),
        "bookmarks": _flatten_outline(reader),
    }


def _flatten_outline(reader: Any) -> list[dict[str, Any]]:
    try:
        outline = reader.outline
    except Exception:
        return []

    rows: list[dict[str, Any]] = []

    def walk(items: list[Any], level: int, parent_titles: list[str]) -> None:
        last_title = ""
        for item in items:
            if isinstance(item, list):
                walk(item, level + 1, parent_titles + ([last_title] if last_title else []))
                continue
            title = _clean_title(getattr(item, "title", str(item)))
            if not title:
                continue
            try:
                page_number = reader.get_destination_page_number(item) + 1
            except Exception:
                page_number = 1
            rows.append(
                {
                    "title": title,
                    "page_number": max(1, int(page_number)),
                    "level": level,
                    "parent_path": " / ".join(parent_titles),
                }
            )
            last_title = title

    if isinstance(outline, list):
        walk(outline, 1, [])
    return rows


def _clean_title(value: str) -> str:
    return " ".join(str(value).replace("\x00", "").split())


def _fingerprint(path: Path) -> str:
    stat = path.stat()
    payload = f"{path.name}:{stat.st_size}:{stat.st_mtime_ns}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()

