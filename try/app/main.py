from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from sqlite3 import IntegrityError
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .book_indexer import BOOK_DIR, index_books, link_topics_to_books
from .database import get_connection, init_db, json_dump, row_to_dict, rows_to_dicts
from .seed import seed_default_content, seed_lab_resources, seed_study_questions


ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "static"
SESSION_COOKIE = "study408_session"
SESSION_SECONDS = 7 * 24 * 60 * 60
ADMIN_PASSWORD = os.getenv("STUDY408_ADMIN_PASSWORD", "408admin")
APP_SECRET_KEY = os.getenv("STUDY408_SECRET_KEY", "dev-secret-change-me")
COOKIE_SECURE = os.getenv("STUDY408_COOKIE_SECURE", "0") == "1"


class LoginRequest(BaseModel):
    password: str


class SubjectIn(BaseModel):
    name: str
    slug: str
    icon: str = ""
    color: str = "#2563eb"
    exam_weight: str = ""
    description: str = ""
    sort_order: int = 0


class ChapterIn(BaseModel):
    subject_id: int
    title: str
    summary: str = ""
    difficulty: str = "中"
    sort_order: int = 0


class TopicIn(BaseModel):
    chapter_id: int
    title: str
    content_md: str = ""
    goals: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    wangdao_refs: str = ""
    priority: str = "B"
    estimated_minutes: int = 45
    sort_order: int = 0


class QuestionIn(BaseModel):
    topic_id: int
    type: str = "short"
    stem: str
    options: list[str] = Field(default_factory=list)
    answer: str = ""
    explanation: str = ""
    difficulty: str = "中"
    tags: list[str] = Field(default_factory=list)
    source: str = ""
    answer_mode: str = "self_check"
    sort_order: int = 0


class ResourceIn(BaseModel):
    topic_id: int
    title: str
    url: str = ""
    kind: str = "note"
    note: str = ""
    sort_order: int = 0


class TopicProgressIn(BaseModel):
    completed: bool
    study_minutes: int = 0


class QuestionAttemptIn(BaseModel):
    submitted_answer: str = ""
    result: str = "unknown"
    duration_seconds: int = 0


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with get_connection() as conn:
        seed_default_content(conn)
        seed_lab_resources(conn)
        seed_study_questions(conn)
        if conn.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
            try:
                index_books(conn)
            except RuntimeError:
                pass
        elif conn.execute("SELECT COUNT(*) FROM topic_book_links").fetchone()[0] == 0:
            link_topics_to_books(conn)
    yield


app = FastAPI(
    title="计算机 408 学习系统",
    description="A maintainable study system for Computer Science 408 exam preparation.",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _session_payload() -> dict[str, Any]:
    return {"role": "admin", "exp": int(time.time()) + SESSION_SECONDS}


def _sign_session(payload: dict[str, Any]) -> str:
    body = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    signature = hmac.new(
        APP_SECRET_KEY.encode("utf-8"),
        body.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{body}.{signature}"


def _verify_session(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    body, signature = token.rsplit(".", 1)
    expected = hmac.new(
        APP_SECRET_KEY.encode("utf-8"),
        body.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return False
    try:
        payload = json.loads(base64.urlsafe_b64decode(body.encode("ascii")))
    except (ValueError, json.JSONDecodeError):
        return False
    return payload.get("role") == "admin" and int(payload.get("exp", 0)) >= int(time.time())


def require_admin(request: Request) -> None:
    if not _verify_session(request.cookies.get(SESSION_COOKIE)):
        raise HTTPException(status_code=401, detail="需要管理员登录")


def _get_item(table: str, item_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        item = row_to_dict(conn.execute(f"SELECT * FROM {table} WHERE id = ?", (item_id,)).fetchone())
    if item is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    return item


def _safe_commit(fn):
    try:
        with get_connection() as conn:
            result = fn(conn)
            conn.commit()
            return result
    except IntegrityError as exc:
        raise HTTPException(status_code=400, detail=f"数据约束错误：{exc}") from exc


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/catalog")
def catalog() -> dict[str, Any]:
    with get_connection() as conn:
        subjects = rows_to_dicts(
            conn.execute("SELECT * FROM subjects ORDER BY sort_order, id").fetchall()
        )
        total_topics = conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
        total_questions = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
        total_minutes = conn.execute("SELECT COALESCE(SUM(estimated_minutes), 0) FROM topics").fetchone()[0]

        for subject in subjects:
            chapters = rows_to_dicts(
                conn.execute(
                    """
                    SELECT c.*,
                           COUNT(t.id) AS topic_count,
                           COALESCE(SUM(t.estimated_minutes), 0) AS estimated_minutes
                    FROM chapters c
                    LEFT JOIN topics t ON t.chapter_id = c.id
                    WHERE c.subject_id = ?
                    GROUP BY c.id
                    ORDER BY c.sort_order, c.id
                    """,
                    (subject["id"],),
                ).fetchall()
            )
            for chapter in chapters:
                chapter["topics"] = rows_to_dicts(
                    conn.execute(
                        """
                        SELECT t.*,
                               (SELECT COUNT(*) FROM questions q WHERE q.topic_id = t.id) AS question_count,
                               (SELECT COUNT(*) FROM resources r WHERE r.topic_id = t.id) AS resource_count,
                               (SELECT COUNT(*) FROM topic_book_links tbl WHERE tbl.topic_id = t.id) AS book_link_count
                        FROM topics t
                        WHERE t.chapter_id = ?
                        ORDER BY t.sort_order, t.id
                        """,
                        (chapter["id"],),
                    ).fetchall()
                )
            subject["chapters"] = chapters

    return {
        "subjects": subjects,
        "totals": {
            "subjects": len(subjects),
            "topics": total_topics,
            "questions": total_questions,
            "minutes": total_minutes,
        },
    }


@app.get("/api/topics/{topic_id}")
def topic_detail(topic_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        topic = row_to_dict(
            conn.execute(
                """
                SELECT t.*, c.title AS chapter_title, c.subject_id,
                       s.name AS subject_name, s.color AS subject_color, s.icon AS subject_icon
                FROM topics t
                JOIN chapters c ON c.id = t.chapter_id
                JOIN subjects s ON s.id = c.subject_id
                WHERE t.id = ?
                """,
                (topic_id,),
            ).fetchone()
        )
        if topic is None:
            raise HTTPException(status_code=404, detail="考点不存在")
        topic["questions"] = rows_to_dicts(
            conn.execute(
                "SELECT * FROM questions WHERE topic_id = ? ORDER BY sort_order, id",
                (topic_id,),
            ).fetchall()
        )
        topic["resources"] = rows_to_dicts(
            conn.execute(
                "SELECT * FROM resources WHERE topic_id = ? ORDER BY sort_order, id",
                (topic_id,),
            ).fetchall()
        )
        topic["book_links"] = rows_to_dicts(
            conn.execute(
                """
                SELECT tbl.*, b.title AS book_title, b.filename, b.page_count,
                       bm.title AS bookmark_title, bm.parent_path, bm.level
                FROM topic_book_links tbl
                JOIN books b ON b.id = tbl.book_id
                LEFT JOIN book_bookmarks bm ON bm.id = tbl.bookmark_id
                WHERE tbl.topic_id = ?
                ORDER BY tbl.is_primary DESC, tbl.match_score DESC, tbl.id
                """,
                (topic_id,),
            ).fetchall()
        )
    return topic


@app.get("/api/search")
def search(q: str = "") -> dict[str, Any]:
    keyword = f"%{q.strip()}%"
    if not q.strip():
        return {"topics": [], "questions": []}
    with get_connection() as conn:
        topics = rows_to_dicts(
            conn.execute(
                """
                SELECT t.*, c.title AS chapter_title, s.name AS subject_name, s.color AS subject_color
                FROM topics t
                JOIN chapters c ON c.id = t.chapter_id
                JOIN subjects s ON s.id = c.subject_id
                WHERE t.title LIKE ?
                   OR t.content_md LIKE ?
                   OR t.tags_json LIKE ?
                   OR t.wangdao_refs LIKE ?
                ORDER BY s.sort_order, c.sort_order, t.sort_order
                LIMIT 30
                """,
                (keyword, keyword, keyword, keyword),
            ).fetchall()
        )
        questions = rows_to_dicts(
            conn.execute(
                """
                SELECT q.*, t.title AS topic_title, s.name AS subject_name
                FROM questions q
                JOIN topics t ON t.id = q.topic_id
                JOIN chapters c ON c.id = t.chapter_id
                JOIN subjects s ON s.id = c.subject_id
                WHERE q.stem LIKE ? OR q.answer LIKE ? OR q.explanation LIKE ?
                ORDER BY s.sort_order, c.sort_order, t.sort_order, q.sort_order
                LIMIT 30
                """,
                (keyword, keyword, keyword),
            ).fetchall()
        )
    return {"topics": topics, "questions": questions}


@app.get("/api/study/random-topic")
def random_topic(subject_id: int | None = None, unfinished: bool = True) -> dict[str, Any]:
    params: list[Any] = []
    clauses: list[str] = []
    if subject_id is not None:
        clauses.append("s.id = ?")
        params.append(subject_id)
    if unfinished:
        clauses.append("COALESCE(tp.status, 'not_started') != 'completed'")
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    def pick(conn, sql_where: str, sql_params: list[Any]):
        return row_to_dict(
            conn.execute(
                f"""
                SELECT t.*, c.title AS chapter_title, s.id AS subject_id,
                       s.name AS subject_name, s.color AS subject_color,
                       tbl.book_id AS primary_book_id,
                       tbl.bookmark_id AS primary_bookmark_id,
                       tbl.page_number AS primary_page_number,
                       tbl.label AS primary_bookmark_label
                FROM topics t
                JOIN chapters c ON c.id = t.chapter_id
                JOIN subjects s ON s.id = c.subject_id
                LEFT JOIN topic_progress tp ON tp.topic_id = t.id
                LEFT JOIN topic_book_links tbl ON tbl.topic_id = t.id AND tbl.is_primary = 1
                {sql_where}
                ORDER BY RANDOM()
                LIMIT 1
                """,
                sql_params,
            ).fetchone()
        )

    with get_connection() as conn:
        topic = pick(conn, where_sql, params)
        if topic is None and unfinished:
            fallback_clauses = []
            fallback_params: list[Any] = []
            if subject_id is not None:
                fallback_clauses.append("s.id = ?")
                fallback_params.append(subject_id)
            fallback_where = f"WHERE {' AND '.join(fallback_clauses)}" if fallback_clauses else ""
            topic = pick(conn, fallback_where, fallback_params)
    if topic is None:
        raise HTTPException(status_code=404, detail="没有可学习的考点")
    return {"topic": topic}


@app.get("/api/questions")
def questions(subject_id: int | None = None, topic_id: int | None = None) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if subject_id is not None:
        clauses.append("s.id = ?")
        params.append(subject_id)
    if topic_id is not None:
        clauses.append("t.id = ?")
        params.append(topic_id)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection() as conn:
        items = rows_to_dicts(
            conn.execute(
                f"""
                SELECT q.*, t.title AS topic_title, t.priority AS topic_priority,
                       c.title AS chapter_title, s.id AS subject_id,
                       s.name AS subject_name, s.color AS subject_color
                FROM questions q
                JOIN topics t ON t.id = q.topic_id
                JOIN chapters c ON c.id = t.chapter_id
                JOIN subjects s ON s.id = c.subject_id
                {where_sql}
                ORDER BY s.sort_order, c.sort_order, t.sort_order, q.sort_order, q.id
                """,
                params,
            ).fetchall()
        )
    return {"questions": items}


@app.get("/api/books")
def books(subject_id: int | None = None) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if subject_id is not None:
        clauses.append("b.subject_id = ?")
        params.append(subject_id)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection() as conn:
        items = rows_to_dicts(
            conn.execute(
                f"""
                SELECT b.*, s.name AS subject_name, s.color AS subject_color
                FROM books b
                LEFT JOIN subjects s ON s.id = b.subject_id
                {where_sql}
                ORDER BY COALESCE(s.sort_order, 999), b.sort_order, b.id
                """,
                params,
            ).fetchall()
        )
    return {"books": items}


@app.get("/api/books/{book_id}/bookmarks")
def book_bookmarks(book_id: int, q: str = "", limit: int = 120) -> dict[str, Any]:
    limit = max(1, min(limit, 500))
    keyword = f"%{q.strip()}%"
    if q.strip():
        where_sql = "WHERE book_id = ? AND (title LIKE ? OR parent_path LIKE ?)"
        params: list[Any] = [book_id, keyword, keyword]
    else:
        where_sql = "WHERE book_id = ?"
        params = [book_id]

    with get_connection() as conn:
        book = row_to_dict(conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone())
        if book is None:
            raise HTTPException(status_code=404, detail="书籍不存在")
        bookmarks = rows_to_dicts(
            conn.execute(
                f"""
                SELECT *
                FROM book_bookmarks
                {where_sql}
                ORDER BY sort_order, id
                LIMIT ?
                """,
                params + [limit],
            ).fetchall()
        )
    return {"book": book, "bookmarks": bookmarks}


@app.get("/api/books/{book_id}/file", dependencies=[Depends(require_admin)])
def book_file(book_id: int) -> FileResponse:
    with get_connection() as conn:
        book = row_to_dict(conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone())
    if book is None:
        raise HTTPException(status_code=404, detail="书籍不存在")

    pdf_path = (ROOT_DIR / book["relative_path"]).resolve()
    book_root = BOOK_DIR.resolve()
    if not pdf_path.is_file() or not pdf_path.is_relative_to(book_root):
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=book["filename"],
        content_disposition_type="inline",
    )


@app.get("/api/progress")
def progress() -> dict[str, Any]:
    with get_connection() as conn:
        completed_topic_ids = [
            row["topic_id"]
            for row in conn.execute(
                "SELECT topic_id FROM topic_progress WHERE status = 'completed'"
            ).fetchall()
        ]
        question_stats = {
            str(row["question_id"]): {
                "right": row["right_count"] or 0,
                "wrong": row["wrong_count"] or 0,
                "attempts": row["attempts"] or 0,
            }
            for row in conn.execute(
                """
                SELECT question_id,
                       COUNT(*) AS attempts,
                       SUM(CASE WHEN result = 'right' THEN 1 ELSE 0 END) AS right_count,
                       SUM(CASE WHEN result = 'wrong' THEN 1 ELSE 0 END) AS wrong_count
                FROM question_attempts
                GROUP BY question_id
                """
            ).fetchall()
        }
    return {
        "completed_topic_ids": completed_topic_ids,
        "question_stats": question_stats,
    }


@app.post("/api/progress/topics/{topic_id}")
def update_topic_progress(topic_id: int, payload: TopicProgressIn) -> dict[str, Any]:
    def action(conn):
        row = conn.execute(
            """
            SELECT t.id AS topic_id, s.id AS subject_id
            FROM topics t
            JOIN chapters c ON c.id = t.chapter_id
            JOIN subjects s ON s.id = c.subject_id
            WHERE t.id = ?
            """,
            (topic_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="考点不存在")

        if payload.completed:
            conn.execute(
                """
                INSERT INTO topic_progress
                    (topic_id, status, completed_at, last_viewed_at, study_minutes, review_count)
                VALUES (?, 'completed', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, ?, 1)
                ON CONFLICT(topic_id) DO UPDATE SET
                    status = 'completed',
                    completed_at = COALESCE(topic_progress.completed_at, CURRENT_TIMESTAMP),
                    last_viewed_at = CURRENT_TIMESTAMP,
                    study_minutes = topic_progress.study_minutes + excluded.study_minutes,
                    review_count = topic_progress.review_count + 1,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (topic_id, max(0, payload.study_minutes)),
            )
            event_type = "topic_completed"
            result = "completed"
        else:
            conn.execute(
                """
                INSERT INTO topic_progress (topic_id, status, last_viewed_at)
                VALUES (?, 'in_progress', CURRENT_TIMESTAMP)
                ON CONFLICT(topic_id) DO UPDATE SET
                    status = 'in_progress',
                    completed_at = NULL,
                    last_viewed_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (topic_id,),
            )
            event_type = "topic_uncompleted"
            result = "in_progress"

        conn.execute(
            """
            INSERT INTO study_events (event_type, subject_id, topic_id, result, value)
            VALUES (?, ?, ?, ?, ?)
            """,
            (event_type, row["subject_id"], topic_id, result, max(0, payload.study_minutes)),
        )
        return topic_id

    _safe_commit(action)
    return {"ok": True}


@app.post("/api/questions/{question_id}/attempts")
def create_question_attempt(question_id: int, payload: QuestionAttemptIn) -> dict[str, Any]:
    result = payload.result if payload.result in {"right", "wrong", "unknown"} else "unknown"

    def action(conn):
        row = conn.execute(
            """
            SELECT q.id AS question_id, t.id AS topic_id, s.id AS subject_id
            FROM questions q
            JOIN topics t ON t.id = q.topic_id
            JOIN chapters c ON c.id = t.chapter_id
            JOIN subjects s ON s.id = c.subject_id
            WHERE q.id = ?
            """,
            (question_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="题目不存在")

        cursor = conn.execute(
            """
            INSERT INTO question_attempts
                (question_id, topic_id, subject_id, submitted_answer, result, duration_seconds)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                question_id,
                row["topic_id"],
                row["subject_id"],
                payload.submitted_answer,
                result,
                max(0, payload.duration_seconds),
            ),
        )
        conn.execute(
            """
            INSERT INTO study_events (event_type, subject_id, topic_id, question_id, result, value)
            VALUES ('question_attempted', ?, ?, ?, ?, ?)
            """,
            (
                row["subject_id"],
                row["topic_id"],
                question_id,
                result,
                max(0, payload.duration_seconds),
            ),
        )
        return cursor.lastrowid

    attempt_id = _safe_commit(action)
    return _get_item("question_attempts", attempt_id)


@app.get("/api/analytics")
def analytics() -> dict[str, Any]:
    with get_connection() as conn:
        subjects = rows_to_dicts(conn.execute("SELECT * FROM subjects ORDER BY sort_order, id").fetchall())
        by_subject = []
        for subject in subjects:
            topic_stats = conn.execute(
                """
                SELECT COUNT(t.id) AS total_topics,
                       SUM(CASE WHEN tp.status = 'completed' THEN 1 ELSE 0 END) AS completed_topics,
                       COALESCE(SUM(t.estimated_minutes), 0) AS planned_minutes,
                       COALESCE(SUM(CASE WHEN tp.status = 'completed' THEN t.estimated_minutes ELSE 0 END), 0) AS completed_minutes
                FROM subjects s
                LEFT JOIN chapters c ON c.subject_id = s.id
                LEFT JOIN topics t ON t.chapter_id = c.id
                LEFT JOIN topic_progress tp ON tp.topic_id = t.id
                WHERE s.id = ?
                """,
                (subject["id"],),
            ).fetchone()
            attempt_stats = conn.execute(
                """
                SELECT COUNT(*) AS attempts,
                       SUM(CASE WHEN result = 'right' THEN 1 ELSE 0 END) AS right_count,
                       SUM(CASE WHEN result = 'wrong' THEN 1 ELSE 0 END) AS wrong_count
                FROM question_attempts
                WHERE subject_id = ?
                """,
                (subject["id"],),
            ).fetchone()
            attempts = attempt_stats["attempts"] or 0
            right_count = attempt_stats["right_count"] or 0
            wrong_count = attempt_stats["wrong_count"] or 0
            by_subject.append(
                {
                    "id": subject["id"],
                    "name": subject["name"],
                    "color": subject["color"],
                    "total_topics": topic_stats["total_topics"] or 0,
                    "completed_topics": topic_stats["completed_topics"] or 0,
                    "planned_minutes": topic_stats["planned_minutes"] or 0,
                    "completed_minutes": topic_stats["completed_minutes"] or 0,
                    "attempts": attempts,
                    "right": right_count,
                    "wrong": wrong_count,
                    "accuracy": round(right_count * 100 / attempts) if attempts else 0,
                }
            )

        totals = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM topics) AS total_topics,
                (SELECT COUNT(*) FROM topic_progress WHERE status = 'completed') AS completed_topics,
                (SELECT COUNT(*) FROM question_attempts) AS attempts,
                (SELECT SUM(CASE WHEN result = 'right' THEN 1 ELSE 0 END) FROM question_attempts) AS right_count,
                (SELECT COUNT(DISTINCT date(created_at)) FROM study_events) AS active_days
            """
        ).fetchone()

        weak_topics = rows_to_dicts(
            conn.execute(
                """
                WITH topic_stats AS (
                    SELECT t.id, t.title, t.priority, c.title AS chapter_title,
                           s.name AS subject_name, s.color AS subject_color,
                           s.sort_order AS subject_order,
                           c.sort_order AS chapter_order,
                           t.sort_order AS topic_order,
                           COALESCE(SUM(CASE WHEN qa.result = 'wrong' THEN 1 ELSE 0 END), 0) AS wrong,
                           COALESCE(SUM(CASE WHEN qa.result = 'right' THEN 1 ELSE 0 END), 0) AS right,
                           COUNT(qa.id) AS attempts,
                           COALESCE(tp.status, 'not_started') AS status
                    FROM topics t
                    JOIN chapters c ON c.id = t.chapter_id
                    JOIN subjects s ON s.id = c.subject_id
                    LEFT JOIN topic_progress tp ON tp.topic_id = t.id
                    LEFT JOIN questions q ON q.topic_id = t.id
                    LEFT JOIN question_attempts qa ON qa.question_id = q.id
                    GROUP BY t.id
                )
                SELECT id, title, priority, chapter_title, subject_name, subject_color,
                       wrong, right, attempts, status
                FROM topic_stats
                WHERE wrong > right OR (priority = 'A' AND status != 'completed')
                ORDER BY (wrong - right) DESC, priority, attempts DESC,
                         subject_order, chapter_order, topic_order
                LIMIT 12
                """
            ).fetchall()
        )

        daily = rows_to_dicts(
            conn.execute(
                """
                SELECT date(created_at) AS day,
                       COUNT(*) AS events,
                       SUM(CASE WHEN event_type = 'question_attempted' THEN 1 ELSE 0 END) AS attempts,
                       SUM(CASE WHEN event_type = 'topic_completed' THEN 1 ELSE 0 END) AS completed
                FROM study_events
                WHERE created_at >= datetime('now', '-13 days')
                GROUP BY date(created_at)
                ORDER BY day
                """
            ).fetchall()
        )

        books_summary = rows_to_dicts(
            conn.execute(
                """
                SELECT b.id, b.title, b.page_count, b.bookmark_count,
                       b.indexed_at, s.name AS subject_name
                FROM books b
                LEFT JOIN subjects s ON s.id = b.subject_id
                ORDER BY COALESCE(s.sort_order, 999), b.sort_order, b.id
                """
            ).fetchall()
        )

    attempts = totals["attempts"] or 0
    right_count = totals["right_count"] or 0
    return {
        "totals": {
            "total_topics": totals["total_topics"] or 0,
            "completed_topics": totals["completed_topics"] or 0,
            "attempts": attempts,
            "right": right_count,
            "accuracy": round(right_count * 100 / attempts) if attempts else 0,
            "active_days": totals["active_days"] or 0,
        },
        "by_subject": by_subject,
        "weak_topics": weak_topics,
        "daily": daily,
        "books": books_summary,
    }


@app.post("/api/admin/login")
def admin_login(payload: LoginRequest, response: Response) -> dict[str, bool]:
    if not hmac.compare_digest(payload.password, ADMIN_PASSWORD):
        raise HTTPException(status_code=401, detail="密码错误")
    response.set_cookie(
        SESSION_COOKIE,
        _sign_session(_session_payload()),
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return {"ok": True}


@app.post("/api/admin/logout")
def admin_logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/admin/me")
def admin_me(_: None = Depends(require_admin)) -> dict[str, bool]:
    return {"authenticated": True}


@app.get("/api/admin/export", dependencies=[Depends(require_admin)])
def export_data() -> dict[str, Any]:
    with get_connection() as conn:
        return {
            "subjects": rows_to_dicts(conn.execute("SELECT * FROM subjects ORDER BY sort_order, id").fetchall()),
            "chapters": rows_to_dicts(conn.execute("SELECT * FROM chapters ORDER BY subject_id, sort_order, id").fetchall()),
            "topics": rows_to_dicts(conn.execute("SELECT * FROM topics ORDER BY chapter_id, sort_order, id").fetchall()),
            "questions": rows_to_dicts(conn.execute("SELECT * FROM questions ORDER BY topic_id, sort_order, id").fetchall()),
            "resources": rows_to_dicts(conn.execute("SELECT * FROM resources ORDER BY topic_id, sort_order, id").fetchall()),
            "books": rows_to_dicts(conn.execute("SELECT * FROM books ORDER BY subject_id, sort_order, id").fetchall()),
            "book_bookmarks": rows_to_dicts(conn.execute("SELECT * FROM book_bookmarks ORDER BY book_id, sort_order, id").fetchall()),
            "topic_book_links": rows_to_dicts(conn.execute("SELECT * FROM topic_book_links ORDER BY topic_id, is_primary DESC, match_score DESC").fetchall()),
            "topic_progress": rows_to_dicts(conn.execute("SELECT * FROM topic_progress ORDER BY updated_at DESC").fetchall()),
            "question_attempts": rows_to_dicts(conn.execute("SELECT * FROM question_attempts ORDER BY created_at DESC").fetchall()),
        }


@app.post("/api/admin/books/reindex", dependencies=[Depends(require_admin)])
def reindex_books() -> dict[str, int]:
    return _safe_commit(lambda conn: index_books(conn))


@app.post("/api/admin/subjects", dependencies=[Depends(require_admin)])
def create_subject(item: SubjectIn) -> dict[str, Any]:
    def action(conn):
        cursor = conn.execute(
            """
            INSERT INTO subjects (name, slug, icon, color, exam_weight, description, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.name,
                item.slug,
                item.icon,
                item.color,
                item.exam_weight,
                item.description,
                item.sort_order,
            ),
        )
        return cursor.lastrowid

    return _get_item("subjects", _safe_commit(action))


@app.put("/api/admin/subjects/{subject_id}", dependencies=[Depends(require_admin)])
def update_subject(subject_id: int, item: SubjectIn) -> dict[str, Any]:
    def action(conn):
        conn.execute(
            """
            UPDATE subjects
            SET name = ?, slug = ?, icon = ?, color = ?, exam_weight = ?,
                description = ?, sort_order = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                item.name,
                item.slug,
                item.icon,
                item.color,
                item.exam_weight,
                item.description,
                item.sort_order,
                subject_id,
            ),
        )
        return subject_id

    return _get_item("subjects", _safe_commit(action))


@app.delete("/api/admin/subjects/{subject_id}", dependencies=[Depends(require_admin)])
def delete_subject(subject_id: int) -> dict[str, bool]:
    def action(conn):
        conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
        return True

    _safe_commit(action)
    return {"ok": True}


@app.post("/api/admin/chapters", dependencies=[Depends(require_admin)])
def create_chapter(item: ChapterIn) -> dict[str, Any]:
    def action(conn):
        cursor = conn.execute(
            """
            INSERT INTO chapters (subject_id, title, summary, difficulty, sort_order)
            VALUES (?, ?, ?, ?, ?)
            """,
            (item.subject_id, item.title, item.summary, item.difficulty, item.sort_order),
        )
        return cursor.lastrowid

    return _get_item("chapters", _safe_commit(action))


@app.put("/api/admin/chapters/{chapter_id}", dependencies=[Depends(require_admin)])
def update_chapter(chapter_id: int, item: ChapterIn) -> dict[str, Any]:
    def action(conn):
        conn.execute(
            """
            UPDATE chapters
            SET subject_id = ?, title = ?, summary = ?, difficulty = ?,
                sort_order = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (item.subject_id, item.title, item.summary, item.difficulty, item.sort_order, chapter_id),
        )
        return chapter_id

    return _get_item("chapters", _safe_commit(action))


@app.delete("/api/admin/chapters/{chapter_id}", dependencies=[Depends(require_admin)])
def delete_chapter(chapter_id: int) -> dict[str, bool]:
    def action(conn):
        conn.execute("DELETE FROM chapters WHERE id = ?", (chapter_id,))
        return True

    _safe_commit(action)
    return {"ok": True}


@app.post("/api/admin/topics", dependencies=[Depends(require_admin)])
def create_topic(item: TopicIn) -> dict[str, Any]:
    def action(conn):
        cursor = conn.execute(
            """
            INSERT INTO topics
                (chapter_id, title, content_md, goals_json, tags_json, wangdao_refs,
                 priority, estimated_minutes, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.chapter_id,
                item.title,
                item.content_md,
                json_dump(item.goals),
                json_dump(item.tags),
                item.wangdao_refs,
                item.priority,
                item.estimated_minutes,
                item.sort_order,
            ),
        )
        return cursor.lastrowid

    return _get_item("topics", _safe_commit(action))


@app.put("/api/admin/topics/{topic_id}", dependencies=[Depends(require_admin)])
def update_topic(topic_id: int, item: TopicIn) -> dict[str, Any]:
    def action(conn):
        conn.execute(
            """
            UPDATE topics
            SET chapter_id = ?, title = ?, content_md = ?, goals_json = ?,
                tags_json = ?, wangdao_refs = ?, priority = ?,
                estimated_minutes = ?, sort_order = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                item.chapter_id,
                item.title,
                item.content_md,
                json_dump(item.goals),
                json_dump(item.tags),
                item.wangdao_refs,
                item.priority,
                item.estimated_minutes,
                item.sort_order,
                topic_id,
            ),
        )
        return topic_id

    return _get_item("topics", _safe_commit(action))


@app.delete("/api/admin/topics/{topic_id}", dependencies=[Depends(require_admin)])
def delete_topic(topic_id: int) -> dict[str, bool]:
    def action(conn):
        conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
        return True

    _safe_commit(action)
    return {"ok": True}


@app.post("/api/admin/questions", dependencies=[Depends(require_admin)])
def create_question(item: QuestionIn) -> dict[str, Any]:
    def action(conn):
        cursor = conn.execute(
            """
            INSERT INTO questions
                (topic_id, type, stem, options_json, answer, explanation, difficulty,
                 tags_json, source, answer_mode, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.topic_id,
                item.type,
                item.stem,
                json_dump(item.options),
                item.answer,
                item.explanation,
                item.difficulty,
                json_dump(item.tags),
                item.source,
                item.answer_mode,
                item.sort_order,
            ),
        )
        return cursor.lastrowid

    return _get_item("questions", _safe_commit(action))


@app.put("/api/admin/questions/{question_id}", dependencies=[Depends(require_admin)])
def update_question(question_id: int, item: QuestionIn) -> dict[str, Any]:
    def action(conn):
        conn.execute(
            """
            UPDATE questions
            SET topic_id = ?, type = ?, stem = ?, options_json = ?, answer = ?,
                explanation = ?, difficulty = ?, tags_json = ?, source = ?,
                answer_mode = ?, sort_order = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                item.topic_id,
                item.type,
                item.stem,
                json_dump(item.options),
                item.answer,
                item.explanation,
                item.difficulty,
                json_dump(item.tags),
                item.source,
                item.answer_mode,
                item.sort_order,
                question_id,
            ),
        )
        return question_id

    return _get_item("questions", _safe_commit(action))


@app.delete("/api/admin/questions/{question_id}", dependencies=[Depends(require_admin)])
def delete_question(question_id: int) -> dict[str, bool]:
    def action(conn):
        conn.execute("DELETE FROM questions WHERE id = ?", (question_id,))
        return True

    _safe_commit(action)
    return {"ok": True}


@app.post("/api/admin/resources", dependencies=[Depends(require_admin)])
def create_resource(item: ResourceIn) -> dict[str, Any]:
    def action(conn):
        cursor = conn.execute(
            """
            INSERT INTO resources (topic_id, title, url, kind, note, sort_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (item.topic_id, item.title, item.url, item.kind, item.note, item.sort_order),
        )
        return cursor.lastrowid

    return _get_item("resources", _safe_commit(action))


@app.put("/api/admin/resources/{resource_id}", dependencies=[Depends(require_admin)])
def update_resource(resource_id: int, item: ResourceIn) -> dict[str, Any]:
    def action(conn):
        conn.execute(
            """
            UPDATE resources
            SET topic_id = ?, title = ?, url = ?, kind = ?, note = ?,
                sort_order = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (item.topic_id, item.title, item.url, item.kind, item.note, item.sort_order, resource_id),
        )
        return resource_id

    return _get_item("resources", _safe_commit(action))


@app.delete("/api/admin/resources/{resource_id}", dependencies=[Depends(require_admin)])
def delete_resource(resource_id: int) -> dict[str, bool]:
    def action(conn):
        conn.execute("DELETE FROM resources WHERE id = ?", (resource_id,))
        return True

    _safe_commit(action)
    return {"ok": True}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/reader", include_in_schema=False)
def reader() -> FileResponse:
    return FileResponse(STATIC_DIR / "reader.html")


@app.get("/{path:path}", include_in_schema=False)
def spa_fallback(path: str) -> FileResponse:
    if path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(STATIC_DIR / "index.html")
