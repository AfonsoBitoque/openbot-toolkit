#!/usr/bin/env python3
"""Local SM-2 spaced repetition CLI (SQLite + JSON output, Python 3.11 stdlib only)."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(os.environ.get("SRS_DB_PATH", Path(__file__).resolve().parent / "data" / "srs.sqlite"))


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_date(value: str | None) -> date:
    if not value:
        return date.today()
    return date.fromisoformat(value.strip())


def resolve_db_path(cli_db: str | None) -> Path:
    if cli_db:
        return Path(cli_db).expanduser().resolve()
    env_db = os.environ.get("SRS_DB_PATH")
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
        CREATE TABLE IF NOT EXISTS cards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uc_code TEXT,
            front TEXT NOT NULL,
            back TEXT NOT NULL,
            tags TEXT NOT NULL DEFAULT '[]',
            repetitions INTEGER NOT NULL DEFAULT 0,
            interval_days INTEGER NOT NULL DEFAULT 0,
            ease_factor REAL NOT NULL DEFAULT 2.5,
            next_review TEXT NOT NULL,
            last_reviewed TEXT,
            lapses INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            card_id INTEGER NOT NULL,
            quality INTEGER NOT NULL,
            reviewed_at TEXT NOT NULL,
            review_date TEXT NOT NULL,
            prev_interval INTEGER NOT NULL,
            new_interval INTEGER NOT NULL,
            prev_ease REAL NOT NULL,
            new_ease REAL NOT NULL,
            FOREIGN KEY (card_id) REFERENCES cards(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_cards_next_review ON cards(next_review);
        CREATE INDEX IF NOT EXISTS idx_reviews_date ON reviews(review_date);
        """
    )
    return conn


def row_to_card(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    try:
        item["tags"] = json.loads(item["tags"]) if item.get("tags") else []
    except json.JSONDecodeError:
        item["tags"] = []
    return item


def sm2_update(
    repetitions: int,
    interval_days: int,
    ease_factor: float,
    lapses: int,
    quality: int,
) -> tuple[int, int, float, int]:
    """Compute next SM-2 state for quality in [0..5]."""
    if quality < 3:
        new_reps = 0
        new_interval = 1
        new_lapses = lapses + 1
    else:
        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = max(1, round(interval_days * ease_factor))
        new_reps = repetitions + 1
        new_lapses = lapses

    delta = 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
    new_ease = round(max(1.3, ease_factor + delta), 4)
    return new_reps, new_interval, new_ease, new_lapses


def parse_tags(raw_tags: str | None) -> list[str]:
    if not raw_tags:
        return []
    seen: set[str] = set()
    tags: list[str] = []
    for part in raw_tags.split(","):
        tag = part.strip()
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            tags.append(tag)
    return tags


def json_out(payload: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def cmd_add(args: argparse.Namespace, db_path: Path) -> int:
    uc_code = args.uc.strip().upper() if args.uc else None
    front = args.front.strip()
    back = args.back.strip()
    if not front or not back:
        return json_out({"ok": False, "error": "front e back são obrigatórios."}, 1)

    tags = parse_tags(args.tags)
    review_date = parse_date(args.next_review).isoformat()
    ts = now_iso()

    with connect_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO cards (uc_code, front, back, tags, next_review, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (uc_code, front, back, json.dumps(tags, ensure_ascii=False), review_date, ts),
        )
        row = conn.execute("SELECT * FROM cards WHERE id = ?", (cur.lastrowid,)).fetchone()
    return json_out({"ok": True, "db": str(db_path), "card": row_to_card(row)})


def cmd_due(args: argparse.Namespace, db_path: Path) -> int:
    ref_date = parse_date(args.date).isoformat()
    clauses = ["next_review <= ?"]
    params: list[Any] = [ref_date]

    if args.uc:
        clauses.append("uc_code = ?")
        params.append(args.uc.strip().upper())

    sql = f"""
        SELECT * FROM cards
        WHERE {' AND '.join(clauses)}
        ORDER BY next_review ASC, repetitions ASC, id ASC
    """
    with connect_db(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()

    cards = [row_to_card(r) for r in rows]
    if args.tag:
        target = args.tag.strip().lower()
        cards = [c for c in cards if any(t.lower() == target for t in c["tags"])]

    total_due = len(cards)
    if args.limit and args.limit > 0:
        cards = cards[: args.limit]

    return json_out(
        {
            "ok": True,
            "db": str(db_path),
            "reference_date": ref_date,
            "total_due": total_due,
            "returned": len(cards),
            "cards": cards,
        }
    )


def cmd_review(args: argparse.Namespace, db_path: Path) -> int:
    if args.quality < 0 or args.quality > 5:
        return json_out({"ok": False, "error": "quality deve estar entre 0 e 5."}, 1)

    review_date = parse_date(args.date)
    ts = now_iso()

    with connect_db(db_path) as conn:
        row = conn.execute("SELECT * FROM cards WHERE id = ?", (args.id,)).fetchone()
        if not row:
            return json_out({"ok": False, "error": f"Cartão id={args.id} não encontrado."}, 1)

        prev_interval = int(row["interval_days"])
        prev_ease = float(row["ease_factor"])
        new_reps, new_interval, new_ease, new_lapses = sm2_update(
            repetitions=int(row["repetitions"]),
            interval_days=prev_interval,
            ease_factor=prev_ease,
            lapses=int(row["lapses"]),
            quality=args.quality,
        )
        next_review = (review_date + timedelta(days=new_interval)).isoformat()

        conn.execute(
            """
            UPDATE cards
            SET repetitions = ?, interval_days = ?, ease_factor = ?,
                lapses = ?, next_review = ?, last_reviewed = ?
            WHERE id = ?
            """,
            (new_reps, new_interval, new_ease, new_lapses, next_review, ts, args.id),
        )
        conn.execute(
            """
            INSERT INTO reviews (
                card_id, quality, reviewed_at, review_date,
                prev_interval, new_interval, prev_ease, new_ease
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                args.id,
                args.quality,
                ts,
                review_date.isoformat(),
                prev_interval,
                new_interval,
                prev_ease,
                new_ease,
            ),
        )
        updated = conn.execute("SELECT * FROM cards WHERE id = ?", (args.id,)).fetchone()

    return json_out(
        {
            "ok": True,
            "db": str(db_path),
            "quality": args.quality,
            "previous": {
                "interval_days": prev_interval,
                "ease_factor": prev_ease,
            },
            "card": row_to_card(updated),
        }
    )


def cmd_stats(args: argparse.Namespace, db_path: Path) -> int:
    ref_date = parse_date(args.date).isoformat()
    with connect_db(db_path) as conn:
        totals = conn.execute(
            """
            SELECT
                COUNT(*) AS total_cards,
                SUM(CASE WHEN next_review <= ? THEN 1 ELSE 0 END) AS due_today,
                SUM(CASE WHEN last_reviewed IS NULL THEN 1 ELSE 0 END) AS new_cards,
                SUM(CASE WHEN interval_days >= 21 THEN 1 ELSE 0 END) AS mature_cards,
                AVG(ease_factor) AS avg_ease
            FROM cards
            """,
            (ref_date,),
        ).fetchone()

        reviewed = conn.execute(
            """
            SELECT
                COUNT(*) AS reviewed_today,
                AVG(quality) AS avg_quality_today
            FROM reviews
            WHERE review_date = ?
            """,
            (ref_date,),
        ).fetchone()

        by_uc_rows = conn.execute(
            """
            SELECT
                COALESCE(uc_code, '(sem UC)') AS uc_code,
                COUNT(*) AS total_cards,
                SUM(CASE WHEN next_review <= ? THEN 1 ELSE 0 END) AS due_today
            FROM cards
            GROUP BY COALESCE(uc_code, '(sem UC)')
            ORDER BY uc_code ASC
            """,
            (ref_date,),
        ).fetchall()

    return json_out(
        {
            "ok": True,
            "db": str(db_path),
            "reference_date": ref_date,
            "total_cards": int(totals["total_cards"] or 0),
            "due_today": int(totals["due_today"] or 0),
            "new_cards": int(totals["new_cards"] or 0),
            "mature_cards": int(totals["mature_cards"] or 0),
            "reviewed_today": int(reviewed["reviewed_today"] or 0),
            "avg_ease": round(float(totals["avg_ease"]), 3) if totals["avg_ease"] is not None else None,
            "avg_quality_today": (
                round(float(reviewed["avg_quality_today"]), 2)
                if reviewed["avg_quality_today"] is not None
                else None
            ),
            "by_uc": [
                {
                    "uc_code": r["uc_code"],
                    "total_cards": int(r["total_cards"] or 0),
                    "due_today": int(r["due_today"] or 0),
                }
                for r in by_uc_rows
            ],
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="srs_cli.py",
        description="Motor local de repetição espaçada SM-2 (SQLite + saída JSON).",
    )
    parser.add_argument(
        "--db",
        help=f"Caminho para a base SQLite (omissão: {DEFAULT_DB_PATH} ou $SRS_DB_PATH).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Adiciona um novo flashcard.")
    p_add.add_argument("--uc", help="Código da UC.")
    p_add.add_argument("--front", required=True, help="Pergunta/frente do cartão.")
    p_add.add_argument("--back", required=True, help="Resposta/verso do cartão.")
    p_add.add_argument("--tags", help="Tags separadas por vírgulas.")
    p_add.add_argument("--next-review", help="Data inicial de revisão (YYYY-MM-DD).")

    p_due = sub.add_parser("due", help="Devolve a fila de cartões para revisão.")
    p_due.add_argument("--date", help="Data de referência YYYY-MM-DD (omissão: hoje).")
    p_due.add_argument("--uc", help="Filtrar por código da UC.")
    p_due.add_argument("--tag", help="Filtrar por tag.")
    p_due.add_argument("--limit", type=int, help="Número máximo de cartões a devolver.")

    p_review = sub.add_parser("review", help="Regista uma revisão (qualidade 0–5, SM-2).")
    p_review.add_argument("--id", type=int, required=True, help="ID do cartão.")
    p_review.add_argument(
        "--quality", type=int, required=True, help="Qualidade da resposta (0 a 5)."
    )
    p_review.add_argument("--date", help="Data da revisão YYYY-MM-DD (omissão: hoje).")

    p_stats = sub.add_parser("stats", help="Mostra estatísticas da base SRS.")
    p_stats.add_argument("--date", help="Data de referência YYYY-MM-DD (omissão: hoje).")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    db_path = resolve_db_path(args.db)

    try:
        if args.command == "add":
            return cmd_add(args, db_path)
        if args.command == "due":
            return cmd_due(args, db_path)
        if args.command == "review":
            return cmd_review(args, db_path)
        if args.command == "stats":
            return cmd_stats(args, db_path)
        return json_out({"ok": False, "error": f"Subcomando desconhecido: {args.command}"}, 2)
    except Exception as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())
