#!/usr/bin/env python3
"""Gestor local de despesas pessoais (SQLite + CSV, saida JSON)."""

from __future__ import annotations
import os

import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path

DEFAULT_DB = Path(os.environ.get("EXPENSES_DB", Path(__file__).resolve().parent / "data" / "expenses.sqlite"))


def connect_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tx_date TEXT NOT NULL,
            description TEXT NOT NULL,
            amount REAL NOT NULL,
            currency TEXT DEFAULT 'EUR',
            category TEXT DEFAULT 'outros',
            source TEXT DEFAULT 'manual',
            UNIQUE(tx_date, description, amount, source)
        )
        """
    )
    return conn


def out(data: object, code: int = 0) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))
    sys.exit(code)


def parse_amount(raw: str) -> float:
    s = raw.strip().replace(" ", "").replace("€", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def normalize_date(raw: str) -> str:
    s = raw.strip()[:10]
    if "/" in s:
        parts = s.split("/")
        if len(parts) == 3 and len(parts[2]) == 4:
            return f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
    return s


def pick(row: dict[str, str], keys: list[str]) -> str:
    lowered = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k is not None}
    for k in keys:
        if k in lowered and lowered[k]:
            return lowered[k]
    return ""


def cmd_add(args: argparse.Namespace) -> None:
    with connect_db(Path(args.db)) as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO transactions (tx_date, description, amount, currency, category, source)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    normalize_date(args.date),
                    args.description.strip(),
                    round(args.amount, 2),
                    args.currency.upper(),
                    args.category.strip().lower(),
                    args.source.strip(),
                ),
            )
            out({"ok": True, "inserted": True, "id": cur.lastrowid})
        except sqlite3.IntegrityError:
            out({"ok": True, "inserted": False, "note": "Movimento duplicado ignorado."})


def cmd_import_csv(args: argparse.Namespace) -> None:
    csv_path = Path(args.file)
    if not csv_path.exists():
        out({"ok": False, "error": f"Ficheiro nao encontrado: {csv_path}"}, 1)
    sample = csv_path.read_text(encoding="utf-8-sig", errors="replace")[:2048]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    inserted = 0
    skipped = 0
    with csv_path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        with connect_db(Path(args.db)) as conn:
            for row in reader:
                dt = pick(row, ["data", "date", "started date", "completed date", "tx_date"])
                desc = pick(row, ["descricao", "descrição", "description", "merchant", "movimento"])
                amt_raw = pick(row, ["valor", "amount", "montante"])
                curr = pick(row, ["moeda", "currency"]) or "EUR"
                cat = pick(row, ["categoria", "category"]) or args.default_category
                if not dt or not desc or not amt_raw:
                    skipped += 1
                    continue
                try:
                    amt = round(parse_amount(amt_raw), 2)
                except ValueError:
                    skipped += 1
                    continue
                try:
                    conn.execute(
                        """
                        INSERT INTO transactions (tx_date, description, amount, currency, category, source)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (normalize_date(dt), desc, amt, curr.upper(), cat.lower(), csv_path.name),
                    )
                    inserted += 1
                except sqlite3.IntegrityError:
                    skipped += 1
    out({"ok": True, "file": str(csv_path), "inserted": inserted, "skipped": skipped})


def cmd_summary(args: argparse.Namespace) -> None:
    where = []
    params: list[object] = []
    if args.month:
        where.append("tx_date LIKE ?")
        params.append(f"{args.month}%")
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    with connect_db(Path(args.db)) as conn:
        totals = conn.execute(
            f"""
            SELECT COUNT(*) AS count,
                   ROUND(COALESCE(SUM(CASE WHEN amount < 0 THEN amount ELSE 0 END), 0), 2) AS expenses,
                   ROUND(COALESCE(SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END), 0), 2) AS income,
                   ROUND(COALESCE(SUM(amount), 0), 2) AS net
            FROM transactions{clause}
            """,
            params,
        ).fetchone()
        by_cat = conn.execute(
            f"""
            SELECT category,
                   COUNT(*) AS count,
                   ROUND(SUM(amount), 2) AS total
            FROM transactions{clause}
            GROUP BY category
            ORDER BY total ASC
            """,
            params,
        ).fetchall()
    out({
        "ok": True,
        "month": args.month or "all",
        "totals": dict(totals),
        "by_category": [dict(r) for r in by_cat],
    })


def cmd_list(args: argparse.Namespace) -> None:
    where = []
    params: list[object] = []
    if args.month:
        where.append("tx_date LIKE ?")
        params.append(f"{args.month}%")
    if args.category:
        where.append("category = ?")
        params.append(args.category.lower())
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    params.append(args.limit)
    with connect_db(Path(args.db)) as conn:
        rows = conn.execute(
            f"SELECT * FROM transactions{clause} ORDER BY tx_date DESC, id DESC LIMIT ?",
            params,
        ).fetchall()
    out({"ok": True, "count": len(rows), "transactions": [dict(r) for r in rows]})


def main() -> None:
    p = argparse.ArgumentParser(description="Gestor local de despesas pessoais (SQLite + CSV).")
    p.add_argument("--db", default=str(DEFAULT_DB), help="Caminho da base SQLite")
    sub = p.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("add", help="Adicionar movimento manual")
    pa.add_argument("--date", required=True, help="YYYY-MM-DD ou DD/MM/YYYY")
    pa.add_argument("--description", required=True)
    pa.add_argument("--amount", type=float, required=True, help="Negativo para despesa, positivo para entrada")
    pa.add_argument("--category", default="outros")
    pa.add_argument("--currency", default="EUR")
    pa.add_argument("--source", default="manual")
    pa.set_defaults(func=cmd_add)

    pi = sub.add_parser("import-csv", help="Importar movimentos de CSV (ex.: Revolut ou banco)")
    pi.add_argument("file")
    pi.add_argument("--default-category", default="outros")
    pi.set_defaults(func=cmd_import_csv)

    ps = sub.add_parser("summary", help="Resumo de totais e por categoria")
    ps.add_argument("--month", default="", help="Filtro YYYY-MM")
    ps.set_defaults(func=cmd_summary)

    pl = sub.add_parser("list", help="Listar movimentos")
    pl.add_argument("--month", default="")
    pl.add_argument("--category", default="")
    pl.add_argument("--limit", type=int, default=20)
    pl.set_defaults(func=cmd_list)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
