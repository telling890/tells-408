from __future__ import annotations

import hashlib
import json
import re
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

    links = link_topics_to_books(conn)
    return {"books": imported, "bookmarks": bookmark_total, "links": links}


def link_topics_to_books(conn: sqlite3.Connection) -> int:
    conn.execute("DELETE FROM topic_book_links")
    topics = conn.execute(
        """
        SELECT t.id, t.title, t.tags_json, t.wangdao_refs,
               c.title AS chapter_title, s.id AS subject_id, s.name AS subject_name
        FROM topics t
        JOIN chapters c ON c.id = t.chapter_id
        JOIN subjects s ON s.id = c.subject_id
        ORDER BY s.sort_order, c.sort_order, t.sort_order, t.id
        """
    ).fetchall()

    inserted = 0
    for topic in topics:
        books = conn.execute(
            "SELECT * FROM books WHERE subject_id = ? ORDER BY sort_order, id",
            (topic["subject_id"],),
        ).fetchall()
        if not books:
            continue

        for book in books:
            bookmarks = conn.execute(
                """
                SELECT *
                FROM book_bookmarks
                WHERE book_id = ?
                  AND title NOT LIKE '%答案%'
                  AND title NOT LIKE '%解析%'
                  AND title NOT LIKE '%习题%'
                  AND title NOT LIKE '%试题%'
                ORDER BY sort_order, id
                """,
                (book["id"],),
            ).fetchall()
            candidates = sorted(
                (
                    _score_bookmark(topic, bookmark)
                    for bookmark in bookmarks
                ),
                key=lambda item: item["score"],
                reverse=True,
            )
            selected = [item for item in candidates if item["score"] >= 24][:3]
            if not selected:
                fallback = _fallback_bookmark(topic, bookmarks)
                if fallback:
                    selected = [fallback]

            for index, item in enumerate(selected):
                bookmark = item["bookmark"]
                conn.execute(
                    """
                    INSERT OR IGNORE INTO topic_book_links
                        (topic_id, book_id, bookmark_id, page_number, label,
                         match_score, match_reason, is_primary)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        topic["id"],
                        book["id"],
                        bookmark["id"],
                        bookmark["page_number"],
                        bookmark["title"],
                        item["score"],
                        item["reason"],
                        1 if index == 0 else 0,
                    ),
                )
                inserted += 1
    return inserted


def _score_bookmark(topic: sqlite3.Row, bookmark: sqlite3.Row) -> dict[str, Any]:
    title = _normalize_text(topic["title"])
    chapter = _normalize_text(topic["chapter_title"])
    full = _normalize_text(f"{bookmark['parent_path']} {bookmark['title']}")
    bookmark_title = _normalize_text(bookmark["title"])
    tags = [_normalize_text(tag) for tag in _json_list(topic["tags_json"])]
    keywords = _topic_keywords(topic)
    aliases = _topic_aliases(topic["title"])

    score = 0
    reasons: list[str] = []

    if title and title in full:
        score += 90
        reasons.append("标题直接命中")
    if bookmark_title and bookmark_title in title and len(bookmark_title) >= 3:
        score += 46
        reasons.append("书签标题包含于考点")
    if chapter and chapter in full:
        score += 52
        reasons.append("章节命中")
    elif _is_strong_chapter(chapter):
        score -= 48
        reasons.append("非同章降权")

    for alias in aliases:
        alias_norm = _normalize_text(alias)
        if alias_norm and alias_norm in full:
            score += 42
            reasons.append(f"别名 {alias}")

    for tag in tags:
        if len(tag) >= 2 and tag in full:
            score += 18
            reasons.append(f"标签 {tag}")

    for keyword in keywords:
        if len(keyword) >= 2 and keyword in full:
            score += 12
            reasons.append(f"关键词 {keyword}")

    if bookmark["level"] in (2, 3):
        score += 5
    elif bookmark["level"] >= 4:
        score += 2

    if any(word in full for word in ("目录", "前言", "版权", "扉页", "小结", "总结", "拓展", "疑难")):
        score -= 12

    return {
        "bookmark": bookmark,
        "score": max(0, score),
        "reason": "、".join(dict.fromkeys(reasons)) or "同科目候选",
    }


def _is_strong_chapter(chapter: str) -> bool:
    strong = (
        "传输层",
        "网络层",
        "应用层",
        "数据链路层",
        "物理层",
        "存储系统",
        "指令系统",
        "中央处理器",
        "总线io",
        "进程线程",
        "内存管理",
        "文件系统",
        "io管理",
    )
    return any(item in chapter for item in strong)


def _fallback_bookmark(topic: sqlite3.Row, bookmarks: list[sqlite3.Row]) -> dict[str, Any] | None:
    chapter = _normalize_text(topic["chapter_title"])
    for bookmark in bookmarks:
        full = _normalize_text(f"{bookmark['parent_path']} {bookmark['title']}")
        if chapter and chapter in full:
            return {
                "bookmark": bookmark,
                "score": 18,
                "reason": "章节兜底匹配",
            }
    for bookmark in bookmarks:
        if bookmark["page_number"] >= 10 and bookmark["level"] <= 2:
            return {
                "bookmark": bookmark,
                "score": 8,
                "reason": "科目目录兜底",
            }
    return None


def _topic_keywords(topic: sqlite3.Row) -> list[str]:
    values = [topic["title"], topic["chapter_title"], topic["subject_name"]]
    values.extend(_json_list(topic["tags_json"]))
    words: list[str] = []
    for value in values:
        for part in re.split(r"[、，,/与和及\s]+", str(value)):
            word = _normalize_text(part)
            if len(word) >= 2:
                words.append(word)
    return list(dict.fromkeys(words))


def _topic_aliases(title: str) -> list[str]:
    value = _normalize_text(title)
    aliases: dict[str, list[str]] = {
        "时间复杂度空间复杂度": ["算法效率的度量", "算法和算法评价"],
        "抽象数据类型存储结构": ["数据结构的基本概念", "数据结构三要素"],
        "顺序表链表": ["线性表的顺序表示", "线性表的链式表示", "顺序表和链表的比较"],
        "栈队列递归": ["栈", "队列", "栈和队列的应用", "递归"],
        "二叉树遍历线索二叉树": ["二叉树的遍历", "线索二叉树"],
        "哈夫曼树树森林": ["哈夫曼树", "树与森林", "树、森林和二叉树"],
        "图的存储遍历": ["图的存储", "图的遍历"],
        "最短路径最小生成树拓扑排序": ["最短路径", "最小生成树", "拓扑排序"],
        "查找结构": ["查找", "二叉排序树", "散列"],
        "内部排序": ["排序"],
        "定点数补码溢出": ["定点数的编码表示", "定点数的加减运算", "溢出"],
        "浮点数数据校验": ["浮点数的表示", "校验码"],
        "cache映射命中率": ["Cache", "高速缓冲存储器", "Cache和主存的映射方式"],
        "主存虚拟存储磁盘": ["主存储器", "虚拟存储器", "外部存储器"],
        "指令格式寻址方式": ["指令格式", "寻址方式"],
        "机器指令执行过程": ["指令周期", "指令执行过程"],
        "数据通路控制器": ["数据通路", "控制器"],
        "指令流水线": ["指令流水线"],
        "总线结构性能": ["总线", "总线性能指标"],
        "中断dma": ["中断", "DMA"],
        "进程状态线程": ["进程与线程", "进程的状态与转换", "线程和多线程模型"],
        "处理机调度": ["CPU调度", "调度算法"],
        "信号量经典同步问题": ["同步与互斥", "信号量", "经典同步问题"],
        "死锁银行家算法": ["死锁", "银行家算法"],
        "分页分段地址转换": ["分页管理方式", "分段管理方式", "地址转换"],
        "虚拟内存页面置换": ["虚拟内存", "页面置换算法"],
        "文件组织目录": ["文件系统基础", "目录"],
        "外存分配空闲空间管理": ["文件系统实现", "外存分配", "空闲空间管理"],
        "io控制缓冲": ["I/O管理", "缓冲"],
        "磁盘调度算法": ["磁盘调度算法"],
        "网络体系结构性能指标": ["计算机网络体系结构", "性能指标"],
        "物理层编码传输介质": ["通信基础", "编码与调制", "传输介质"],
        "差错控制滑动窗口": ["差错控制", "流量控制与可靠传输机制", "滑动窗口"],
        "以太网交换vlan": ["以太网", "交换机", "VLAN"],
        "ip地址子网cidr": ["IPv4", "子网划分", "CIDR"],
        "路由协议网络层辅助协议": ["路由算法", "路由协议", "ARP", "ICMP"],
        "udptcp可靠传输": ["UDP", "TCP", "可靠传输"],
        "流量控制拥塞控制": ["流量控制", "拥塞控制"],
        "dnshttp": ["DNS", "HTTP", "域名系统", "域名解析过程", "万维网", "超文本传输协议"],
        "邮件ftp常见应用协议": ["电子邮件", "FTP"],
    }
    return aliases.get(value, [])


def _normalize_text(value: str | None) -> str:
    text = str(value or "").lower()
    text = re.sub(r"\d+(\.\d+)*", "", text)
    text = re.sub(r"[^\w\u4e00-\u9fff]+", "", text)
    text = text.replace("_", "")
    for stop_word in ("与", "和", "及", "的", "之"):
        text = text.replace(stop_word, "")
    return text


def _json_list(value: str | None) -> list[str]:
    if not value:
        return []
    try:
        data = json.loads(value)
    except json.JSONDecodeError:
        return []
    return [str(item) for item in data if str(item).strip()]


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
