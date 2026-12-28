#!/usr/bin/env python3
"""
Local document indexer: stdlib + SQLite FTS5.
Indexes .md, .txt, and .pdf (text via pdftotext when available).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SUPPORTED_SUFFIXES = {".md", ".txt", ".pdf"}
ARTICLE_RE = re.compile(
    r"^(?:ARTIGO|Artigo)\s+(\d+(?:\.\s*º)?)\b.*$",
    re.MULTILINE | re.IGNORECASE,
)
DATE_IN_NAME_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def json_out(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def json_err(message: str, **extra: Any) -> None:
    out = {"ok": False, "error": message}
    out.update(extra)
    json_out(out)
    sys.exit(1)


def connect_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    init_schema(conn)
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS files (
            path TEXT PRIMARY KEY,
            mtime_ns INTEGER NOT NULL,
            size INTEGER NOT NULL,
            content_hash TEXT NOT NULL,
            ext TEXT NOT NULL,
            line_count INTEGER NOT NULL DEFAULT 0,
            indexed_at TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(
            path UNINDEXED,
            line UNINDEXED,
            section,
            body,
            tokenize='unicode61 remove_diacritics 0'
        );
        """
    )
    conn.commit()


def file_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def read_text_file(path: Path) -> tuple[str, list[str]]:
    raw = path.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    return text, lines


def read_pdf_text(path: Path) -> tuple[str | None, str | None]:
    pdftotext = shutil.which("pdftotext")
    if not pdftotext:
        return None, "pdftotext não instalado; PDF ignorado no índice"
    try:
        proc = subprocess.run(
            [pdftotext, "-layout", str(path), "-"],
            capture_output=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"pdftotext falhou: {exc}"
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace")[:200]
        return None, f"pdftotext exit {proc.returncode}: {err}"
    text = proc.stdout.decode("utf-8", errors="replace")
    return text, None


def load_file_lines(path: Path) -> tuple[list[str] | None, str | None, bytes | None]:
    ext = path.suffix.lower()
    if ext in (".md", ".txt"):
        raw = path.read_bytes()
        _, lines = read_text_file(path)
        return lines, None, raw
    if ext == ".pdf":
        text, warn = read_pdf_text(path)
        if text is None:
            return None, warn, path.read_bytes()
        lines = text.splitlines()
        return lines, warn, text.encode("utf-8")
    return None, "tipo não suportado", None


def sections_for_lines(lines: list[str]) -> list[str]:
    current = ""
    sections: list[str] = []
    for line in lines:
        m = ARTICLE_RE.match(line.strip())
        if m:
            num = m.group(1).replace(" ", "")
            if not num.endswith("º"):
                num = f"{num}º" if num.isdigit() else num
            current = f"Artigo {num}"
        sections.append(current)
    return sections


def iter_indexable_files(root: Path) -> list[Path]:
    out: list[Path] = []
    for dirpath, _, filenames in os.walk(root):
        for name in filenames:
            if name.startswith("."):
                continue
            p = Path(dirpath) / name
            if p.suffix.lower() in SUPPORTED_SUFFIXES:
                out.append(p)
    return sorted(out)


def rel_path(root: Path, path: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path.resolve())


def index_folder(root: Path, db_path: Path) -> dict[str, Any]:
    root = root.resolve()
    conn = connect_db(db_path)
    files = iter_indexable_files(root)
    indexed = 0
    skipped = 0
    removed = 0
    warnings: list[dict[str, str]] = []
    sections_count = 0

    seen_paths: set[str] = set()
    for path in files:
        rel = rel_path(root, path)
        seen_paths.add(rel)
        st = path.stat()
        mtime_ns = st.st_mtime_ns
        size = st.st_size

        row = conn.execute(
            "SELECT content_hash, mtime_ns, size FROM files WHERE path = ?",
            (rel,),
        ).fetchone()
        lines, warn, raw = load_file_lines(path)
        if lines is None:
            if warn:
                warnings.append({"path": rel, "message": warn})
            skipped += 1
            continue

        content = raw if raw is not None else "\n".join(lines).encode("utf-8")
        digest = file_hash(content)
        if row and row["content_hash"] == digest:
            skipped += 1
            continue

        conn.execute("DELETE FROM fts WHERE path = ?", (rel,))
        sections = sections_for_lines(lines)
        sections_count += sum(1 for s in sections if s)
        batch: list[tuple[str, int, str, str]] = []
        for i, (line, section) in enumerate(zip(lines, sections), start=1):
            body = line.strip()
            if not body:
                continue
            batch.append((rel, i, section, body))
        conn.executemany(
            "INSERT INTO fts(path, line, section, body) VALUES (?, ?, ?, ?)",
            batch,
        )
        conn.execute(
            """
            INSERT INTO files(path, mtime_ns, size, content_hash, ext, line_count, indexed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
                mtime_ns=excluded.mtime_ns,
                size=excluded.size,
                content_hash=excluded.content_hash,
                ext=excluded.ext,
                line_count=excluded.line_count,
                indexed_at=excluded.indexed_at
            """,
            (
                rel,
                mtime_ns,
                size,
                digest,
                path.suffix.lower(),
                len(lines),
                utc_now_iso(),
            ),
        )
        indexed += 1
        if warn:
            warnings.append({"path": rel, "message": warn})

    stale = conn.execute("SELECT path FROM files").fetchall()
    for row in stale:
        p = row["path"]
        if p not in seen_paths:
            conn.execute("DELETE FROM fts WHERE path = ?", (p,))
            conn.execute("DELETE FROM files WHERE path = ?", (p,))
            removed += 1

    conn.commit()
    stats = db_stats(conn)
    conn.close()
    return {
        "ok": True,
        "root": str(root),
        "db": str(db_path.resolve()),
        "files_discovered": len(files),
        "files_indexed": indexed,
        "files_skipped_unchanged": skipped,
        "files_removed_from_db": removed,
        "sections_with_article": sections_count,
        "warnings": warnings,
        "stats": stats,
    }


def snippet(text: str, query: str, max_len: int = 160) -> str:
    text = " ".join(text.split())
    if len(text) <= max_len:
        return text
    q = query.lower().split()
    lower = text.lower()
    pos = 0
    for term in q:
        i = lower.find(term)
        if i >= 0:
            pos = max(0, i - 40)
            break
    end = min(len(text), pos + max_len)
    piece = text[pos:end]
    if pos > 0:
        piece = "…" + piece
    if end < len(text):
        piece = piece + "…"
    return piece


def search_db(db_path: Path, query: str, limit: int) -> dict[str, Any]:
    if not query.strip():
        json_err("query vazia")
    conn = connect_db(db_path)
    # FTS5 MATCH; escape double quotes in query
    terms = [t for t in re.split(r"\s+", query.strip()) if t]
    match_expr = " ".join(f'"{t.replace(chr(34), "")}"' for t in terms)
    try:
        rows = conn.execute(
            """
            SELECT path, line, section, body,
                   bm25(fts) AS score
            FROM fts
            WHERE fts MATCH ?
            ORDER BY score
            LIMIT ?
            """,
            (match_expr, limit),
        ).fetchall()
    except sqlite3.OperationalError as exc:
        conn.close()
        json_err(f"pesquisa inválida: {exc}")
    hits = []
    for row in rows:
        hits.append(
            {
                "path": row["path"],
                "line": row["line"],
                "section": row["section"] or None,
                "score": round(float(row["score"]), 4),
                "excerpt": snippet(row["body"], query),
            }
        )
    conn.close()
    return {"ok": True, "query": query, "limit": limit, "count": len(hits), "results": hits}


def detect_type(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    return ext or "unknown"


def date_in_name(path: Path) -> str | None:
    m = DATE_IN_NAME_RE.search(path.name)
    return m.group(1) if m else None


def build_manifest(root: Path, out_path: Path) -> dict[str, Any]:
    root = root.resolve()
    entries: list[dict[str, Any]] = []
    for path in iter_indexable_files(root):
        st = path.stat()
        rel = rel_path(root, path)
        entries.append(
            {
                "path": rel,
                "type": detect_type(path),
                "size": st.st_size,
                "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
                .replace(microsecond=0)
                .isoformat(),
                "date_in_name": date_in_name(path),
            }
        )
    payload = {
        "schema": "openbot-doc-manifest/1",
        "root": str(root),
        "generated_at": utc_now_iso(),
        "file_count": len(entries),
        "files": entries,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "out": str(out_path.resolve()), "file_count": len(entries)}


def db_stats(conn: sqlite3.Connection) -> dict[str, Any]:
    files_n = conn.execute("SELECT COUNT(*) AS c FROM files").fetchone()["c"]
    fts_n = conn.execute("SELECT COUNT(*) AS c FROM fts").fetchone()["c"]
    by_ext = {
        row["ext"]: row["c"]
        for row in conn.execute(
            "SELECT ext, COUNT(*) AS c FROM files GROUP BY ext ORDER BY ext"
        ).fetchall()
    }
    articles = conn.execute(
        "SELECT COUNT(*) AS c FROM fts WHERE section != ''"
    ).fetchone()["c"]
    return {
        "files": files_n,
        "fts_rows": fts_n,
        "rows_with_section": articles,
        "by_ext": by_ext,
    }


def cmd_stats(db_path: Path) -> dict[str, Any]:
    if not db_path.is_file():
        json_err("base de dados não encontrada", db=str(db_path))
    conn = connect_db(db_path)
    stats = db_stats(conn)
    last = conn.execute(
        "SELECT MAX(indexed_at) AS last FROM files"
    ).fetchone()["last"]
    conn.close()
    return {"ok": True, "db": str(db_path.resolve()), "last_indexed_at": last, **stats}


def main() -> None:
    parser = argparse.ArgumentParser(description="Indexador local de documentos (FTS5)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_index = sub.add_parser("index", help="Indexar pasta")
    p_index.add_argument("folder", type=Path)
    p_index.add_argument("--db", type=Path, required=True)

    p_search = sub.add_parser("search", help="Pesquisar no índice")
    p_search.add_argument("query")
    p_search.add_argument("--db", type=Path, required=True)
    p_search.add_argument("--limit", type=int, default=10)

    p_manifest = sub.add_parser("manifest", help="Inventário JSON da pasta")
    p_manifest.add_argument("folder", type=Path)
    p_manifest.add_argument("--out", type=Path, required=True)

    p_stats = sub.add_parser("stats", help="Estatísticas da base")
    p_stats.add_argument("--db", type=Path, required=True)

    args = parser.parse_args()
    if args.command == "index":
        json_out(index_folder(args.folder, args.db))
    elif args.command == "search":
        json_out(search_db(args.db, args.query, args.limit))
    elif args.command == "manifest":
        json_out(build_manifest(args.folder, args.out))
    elif args.command == "stats":
        json_out(cmd_stats(args.db))


if __name__ == "__main__":
    main()