#!/usr/bin/env python3
"""Arquivo local de links e leituras (SQLite + FTS5, saida JSON)."""

from __future__ import annotations
import os

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = Path(os.environ.get("READING_VAULT_DB", Path(__file__).resolve().parent / "data" / "reading_vault.sqlite"))


def connect_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            tags TEXT DEFAULT '',
            summary TEXT DEFAULT '',
            content TEXT DEFAULT '',
            status TEXT DEFAULT 'unread',
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
            title, tags, summary, content,
            content='items', content_rowid='id'
        )
        """
    )
    conn.execute(
        """
        CREATE TRIGGER IF NOT EXISTS items_ai AFTER INSERT ON items BEGIN
            INSERT INTO items_fts(rowid, title, tags, summary, content)
            VALUES (new.id, new.title, new.tags, new.summary, new.content);
        END;
        """
    )
    conn.execute(
        """
        CREATE TRIGGER IF NOT EXISTS items_ad AFTER DELETE ON items BEGIN
            INSERT INTO items_fts(items_fts, rowid, title, tags, summary, content)
            VALUES ('delete', old.id, old.title, old.tags, old.summary, old.content);
        END;
        """
    )
    conn.execute(
        """
        CREATE TRIGGER IF NOT EXISTS items_au AFTER UPDATE ON items BEGIN
            INSERT INTO items_fts(items_fts, rowid, title, tags, summary, content)
            VALUES ('delete', old.id, old.title, old.tags, old.summary, old.content);
            INSERT INTO items_fts(rowid, title, tags, summary, content)
            VALUES (new.id, new.title, new.tags, new.summary, new.content);
        END;
        """
    )
    return conn


def out(data: object, code: int = 0) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))
    sys.exit(code)


def cmd_add(args: argparse.Namespace) -> None:
    content = args.content or ""
    if args.content_file:
        content = Path(args.content_file).read_text(encoding="utf-8")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with connect_db(Path(args.db)) as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO items (url, title, tags, summary, content, status, created_at)
                VALUES (?, ?, ?, ?, ?, 'unread', ?)
                """,
                (args.url.strip(), args.title.strip(), args.tags.strip(), args.summary.strip(), content, now),
            )
            item_id = cur.lastrowid
        except sqlite3.IntegrityError:
            conn.execute(
                """
                UPDATE items SET title=?, tags=?, summary=?, content=? WHERE url=?
                """,
                (args.title.strip(), args.tags.strip(), args.summary.strip(), content, args.url.strip()),
            )
            row = conn.execute("SELECT id FROM items WHERE url=?", (args.url.strip(),)).fetchone()
            item_id = row["id"]
    out({"ok": True, "id": item_id, "url": args.url.strip(), "title": args.title.strip()})


def cmd_search(args: argparse.Namespace) -> None:
    with connect_db(Path(args.db)) as conn:
        rows = conn.execute(
            """
            SELECT i.id, i.url, i.title, i.tags, i.summary, i.status, i.created_at,
                   snippet(items_fts, 3, '[', ']', '...', 24) AS snippet,
                   bm25(items_fts) AS score
            FROM items_fts
            JOIN items i ON i.id = items_fts.rowid
            WHERE items_fts MATCH ?
            ORDER BY score
            LIMIT ?
            """,
            (args.query, args.limit),
        ).fetchall()
    out({"ok": True, "count": len(rows), "results": [dict(r) for r in rows]})


def cmd_list(args: argparse.Namespace) -> None:
    sql = "SELECT id, url, title, tags, summary, status, created_at FROM items"
    params: list[object] = []
    if args.status:
        sql += " WHERE status = ?"
        params.append(args.status)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(args.limit)
    with connect_db(Path(args.db)) as conn:
        rows = conn.execute(sql, params).fetchall()
    out({"ok": True, "count": len(rows), "items": [dict(r) for r in rows]})


def cmd_mark_read(args: argparse.Namespace) -> None:
    with connect_db(Path(args.db)) as conn:
        cur = conn.execute("UPDATE items SET status=? WHERE id=?", (args.status, args.id))
        if cur.rowcount == 0:
            out({"ok": False, "error": f"Item {args.id} nao encontrado."}, 1)
    out({"ok": True, "id": args.id, "status": args.status})


def cmd_export_md(args: argparse.Namespace) -> None:
    with connect_db(Path(args.db)) as conn:
        row = conn.execute("SELECT * FROM items WHERE id=?", (args.id,)).fetchone()
    if not row:
        out({"ok": False, "error": f"Item {args.id} nao encontrado."}, 1)
    md = (
        f"---\n"
        f"title: \"{row['title'].replace(chr(34), chr(39))}\"\n"
        f"url: {row['url']}\n"
        f"tags: [{row['tags']}]\n"
        f"status: {row['status']}\n"
        f"created_at: {row['created_at']}\n"
        f"---\n\n"
        f"# {row['title']}\n\n"
        f"Fonte: {row['url']}\n\n"
        f"## Resumo\n{row['summary'] or '(sem resumo)'}\n\n"
        f"## Conteudo\n{row['content'] or '(sem conteudo guardado)'}\n"
    )
    if args.out:
        dest = Path(args.out)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(md, encoding="utf-8")
        out({"ok": True, "id": args.id, "out": str(dest)})
    out({"ok": True, "id": args.id, "markdown": md})


def main() -> None:
    p = argparse.ArgumentParser(description="Arquivo local de links e leituras.")
    p.add_argument("--db", default=str(DEFAULT_DB), help="Caminho da base SQLite")
    sub = p.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("add", help="Guardar ou atualizar um link/artigo")
    pa.add_argument("--url", required=True)
    pa.add_argument("--title", required=True)
    pa.add_argument("--tags", default="")
    pa.add_argument("--summary", default="")
    pa.add_argument("--content", default="")
    pa.add_argument("--content-file", default="")
    pa.set_defaults(func=cmd_add)

    ps = sub.add_parser("search", help="Pesquisar no arquivo com FTS5")
    ps.add_argument("query")
    ps.add_argument("--limit", type=int, default=10)
    ps.set_defaults(func=cmd_search)

    pl = sub.add_parser("list", help="Listar leituras guardadas")
    pl.add_argument("--status", choices=["unread", "read", "archived"], default="")
    pl.add_argument("--limit", type=int, default=20)
    pl.set_defaults(func=cmd_list)

    pm = sub.add_parser("mark", help="Alterar estado de uma leitura")
    pm.add_argument("id", type=int)
    pm.add_argument("--status", choices=["unread", "read", "archived"], default="read")
    pm.set_defaults(func=cmd_mark_read)

    pe = sub.add_parser("export-md", help="Exportar um item para Markdown (compativel com Obsidian)")
    pe.add_argument("id", type=int)
    pe.add_argument("--out", default="")
    pe.set_defaults(func=cmd_export_md)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
