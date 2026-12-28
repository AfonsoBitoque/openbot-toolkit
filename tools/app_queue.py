#!/usr/bin/env python3
"""Fila de apps interna (SQLite + JSON, Python 3.11 stdlib only)."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(os.environ.get("APP_QUEUE_DB", Path(__file__).resolve().parent / "data" / "app_queue.sqlite"))
VALID_STATUSES = (
    "backlog",
    "spec",
    "composer",
    "designer",
    "devops",
    "testflight",
    "done",
    "blocked",
)
VALID_PLATFORMS = ("ios", "web", "cli")
ACTIVE_STATUSES = ("backlog", "spec", "composer", "designer", "devops", "testflight")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def json_out(payload: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def resolve_db_path(cli_db: str | None) -> Path:
    if cli_db:
        return Path(cli_db).expanduser().resolve()
    env_db = os.environ.get("APP_QUEUE_DB_PATH")
    if env_db:
        return Path(env_db).expanduser().resolve()
    return DEFAULT_DB_PATH


def connect_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS apps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            summary TEXT NOT NULL,
            platform TEXT NOT NULL CHECK (platform IN ('ios','web','cli')),
            priority INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
            repo TEXT,
            path TEXT,
            next_slice TEXT,
            status TEXT NOT NULL DEFAULT 'backlog',
            last_error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            app_id INTEGER NOT NULL,
            event_type TEXT NOT NULL,
            from_status TEXT,
            to_status TEXT,
            note TEXT,
            error_text TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_apps_status_prio ON apps(status, priority, id);
        """
    )
    conn.commit()
    return conn


def row_to_app(row: Any) -> dict[str, Any]:
    return dict(row)


def log_history(
    conn: Any,
    app_id: int,
    event_type: str,
    *,
    from_status: str | None = None,
    to_status: str | None = None,
    note: str | None = None,
    error_text: str | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO history (app_id, event_type, from_status, to_status, note, error_text, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (app_id, event_type, from_status, to_status, note, error_text, now_iso()),
    )


def cmd_add(args: argparse.Namespace, db_path: Path) -> int:
    name = args.name.strip()
    summary = args.summary.strip()
    if not name or not summary:
        return json_out({"ok": False, "error": "name e summary são obrigatórios."}, 1)
    if args.priority < 1 or args.priority > 5:
        return json_out({"ok": False, "error": "priority deve estar entre 1 e 5."}, 1)

    ts = now_iso()
    with connect_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO apps (
                name, summary, platform, priority, repo, path, next_slice, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'backlog', ?, ?)
            """,
            (
                name,
                summary,
                args.platform,
                args.priority,
                args.repo,
                args.path,
                args.next_slice,
                ts,
                ts,
            ),
        )
        app_id = cur.lastrowid
        log_history(conn, app_id, "created", to_status="backlog", note="add")
        row = conn.execute("SELECT * FROM apps WHERE id = ?", (app_id,)).fetchone()
        conn.commit()
    return json_out({"ok": True, "db": str(db_path), "app": row_to_app(row)})


def cmd_list(args: argparse.Namespace, db_path: Path) -> int:
    clauses: list[str] = []
    params: list[Any] = []
    if args.status:
        if args.status not in VALID_STATUSES:
            return json_out({"ok": False, "error": f"status inválido: {args.status}"}, 1)
        clauses.append("status = ?")
        params.append(args.status)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect_db(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM apps {where} ORDER BY priority ASC, id ASC",
            params,
        ).fetchall()
    apps = [row_to_app(r) for r in rows]
    return json_out({"ok": True, "db": str(db_path), "count": len(apps), "apps": apps})


def cmd_next(_args: argparse.Namespace, db_path: Path) -> int:
    placeholders = ",".join("?" for _ in ACTIVE_STATUSES)
    with connect_db(db_path) as conn:
        row = conn.execute(
            f"""
            SELECT * FROM apps
            WHERE status IN ({placeholders})
            ORDER BY priority ASC, id ASC
            LIMIT 1
            """,
            ACTIVE_STATUSES,
        ).fetchone()
    if not row:
        return json_out({"ok": True, "db": str(db_path), "app": None, "message": "fila vazia"})
    return json_out({"ok": True, "db": str(db_path), "app": row_to_app(row)})


def cmd_update(args: argparse.Namespace, db_path: Path) -> int:
    with connect_db(db_path) as conn:
        row = conn.execute("SELECT * FROM apps WHERE id = ?", (args.id,)).fetchone()
        if not row:
            return json_out({"ok": False, "error": f"app id={args.id} não encontrada."}, 1)

        old_status = row["status"]
        fields: list[str] = []
        params: list[Any] = []

        if args.status is not None:
            if args.status not in VALID_STATUSES:
                return json_out({"ok": False, "error": f"status inválido: {args.status}"}, 1)
            fields.append("status = ?")
            params.append(args.status)
        if args.next_slice is not None:
            fields.append("next_slice = ?")
            params.append(args.next_slice)
        if args.repo is not None:
            fields.append("repo = ?")
            params.append(args.repo)
        if args.path is not None:
            fields.append("path = ?")
            params.append(args.path)
        if args.error is not None:
            fields.append("last_error = ?")
            params.append(args.error)

        if not fields and args.note is None:
            return json_out({"ok": False, "error": "nada para atualizar."}, 1)

        ts = now_iso()
        if fields:
            fields.append("updated_at = ?")
            params.append(ts)
            params.append(args.id)
            conn.execute(f"UPDATE apps SET {', '.join(fields)} WHERE id = ?", params)

        if args.status is not None and args.status != old_status:
            log_history(
                conn,
                args.id,
                "status_change",
                from_status=old_status,
                to_status=args.status,
                note=args.note,
            )
        elif args.note:
            log_history(conn, args.id, "note", note=args.note)
        if args.error:
            log_history(conn, args.id, "error", error_text=args.error, note=args.note)

        if not fields and (args.note or args.error):
            conn.execute("UPDATE apps SET updated_at = ? WHERE id = ?", (ts, args.id))

        updated = conn.execute("SELECT * FROM apps WHERE id = ?", (args.id,)).fetchone()
        conn.commit()
    return json_out({"ok": True, "db": str(db_path), "app": row_to_app(updated)})


def cmd_history(args: argparse.Namespace, db_path: Path) -> int:
    with connect_db(db_path) as conn:
        app = conn.execute("SELECT id FROM apps WHERE id = ?", (args.id,)).fetchone()
        if not app:
            return json_out({"ok": False, "error": f"app id={args.id} não encontrada."}, 1)
        rows = conn.execute(
            """
            SELECT * FROM history WHERE app_id = ? ORDER BY id ASC
            """,
            (args.id,),
        ).fetchall()
    return json_out(
        {
            "ok": True,
            "db": str(db_path),
            "app_id": args.id,
            "count": len(rows),
            "history": [dict(r) for r in rows],
        }
    )


def cmd_stats(_args: argparse.Namespace, db_path: Path) -> int:
    with connect_db(db_path) as conn:
        by_status = {
            r["status"]: r["n"]
            for r in conn.execute(
                "SELECT status, COUNT(*) AS n FROM apps GROUP BY status"
            ).fetchall()
        }
        by_platform = {
            r["platform"]: r["n"]
            for r in conn.execute(
                "SELECT platform, COUNT(*) AS n FROM apps GROUP BY platform"
            ).fetchall()
        }
        total = conn.execute("SELECT COUNT(*) AS n FROM apps").fetchone()["n"]
    return json_out(
        {
            "ok": True,
            "db": str(db_path),
            "total": total,
            "by_status": by_status,
            "by_platform": by_platform,
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="app_queue.py",
        description="Fila de desenvolvimento de apps (SQLite + JSON).",
    )
    parser.add_argument("--db", help="Caminho SQLite (omissão: data/app_queue.sqlite).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Adiciona item à fila.")
    p_add.add_argument("--name", required=True)
    p_add.add_argument("--summary", required=True)
    p_add.add_argument("--platform", required=True, choices=VALID_PLATFORMS)
    p_add.add_argument("--priority", type=int, default=3)
    p_add.add_argument("--repo")
    p_add.add_argument("--path")
    p_add.add_argument("--next-slice")

    p_list = sub.add_parser("list", help="Lista itens.")
    p_list.add_argument("--status", choices=VALID_STATUSES)

    sub.add_parser("next", help="Próximo item activo (prioridade + id).")

    p_up = sub.add_parser("update", help="Actualiza item.")
    p_up.add_argument("--id", type=int, required=True)
    p_up.add_argument("--status", choices=VALID_STATUSES)
    p_up.add_argument("--next-slice")
    p_up.add_argument("--note")
    p_up.add_argument("--error")
    p_up.add_argument("--repo")
    p_up.add_argument("--path")

    p_hist = sub.add_parser("history", help="Histórico de um item.")
    p_hist.add_argument("--id", type=int, required=True)

    sub.add_parser("stats", help="Contagens por estado e plataforma.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    db_path = resolve_db_path(args.db)
    try:
        if args.command == "add":
            return cmd_add(args, db_path)
        if args.command == "list":
            return cmd_list(args, db_path)
        if args.command == "next":
            return cmd_next(args, db_path)
        if args.command == "update":
            return cmd_update(args, db_path)
        if args.command == "history":
            return cmd_history(args, db_path)
        if args.command == "stats":
            return cmd_stats(args, db_path)
        return json_out({"ok": False, "error": f"Subcomando desconhecido: {args.command}"}, 2)
    except Exception as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())