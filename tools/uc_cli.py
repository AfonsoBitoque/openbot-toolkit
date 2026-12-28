#!/usr/bin/env python3
"""Local academic manager CLI (SQLite + JSON output, Python 3.11 stdlib only)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(os.environ.get("UC_DB_PATH", Path(__file__).resolve().parent / "data" / "academic.sqlite"))
VALID_TASK_TYPES = ("entrega", "frequencia", "exame", "projeto", "outro")
VALID_TASK_STATUSES = ("pending", "in_progress", "done")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    raw = value.strip()
    if not raw:
        return None
    # Accept YYYY-MM-DD or full ISO datetime
    try:
        if len(raw) == 10:
            return date.fromisoformat(raw)
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
    except ValueError as exc:
        raise ValueError(f"Data inválida '{value}' (usa YYYY-MM-DD ou ISO 8601).") from exc


def resolve_db_path(cli_db: str | None) -> Path:
    if cli_db:
        return Path(cli_db).expanduser().resolve()
    env_db = os.environ.get("UC_DB_PATH")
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
        CREATE TABLE IF NOT EXISTS ucs (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            semester TEXT,
            ects REAL,
            notes TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uc_code TEXT,
            title TEXT NOT NULL,
            task_type TEXT NOT NULL DEFAULT 'outro',
            due_date TEXT,
            weight REAL NOT NULL DEFAULT 0.0,
            status TEXT NOT NULL DEFAULT 'pending',
            notes TEXT,
            external_uid TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            completed_at TEXT
        );

        CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_external_uid
            ON tasks(external_uid)
            WHERE external_uid IS NOT NULL;
        """
    )
    return conn


def compute_priority(
    due_date_str: str | None,
    weight: float,
    status: str,
    today: date,
) -> dict[str, Any]:
    if status == "done":
        return {
            "days_left": None,
            "overdue": False,
            "priority_score": 0.0,
            "priority_label": "done",
        }

    weight_norm = max(0.0, min(float(weight or 0.0), 100.0))
    weight_score = weight_norm * 0.4  # 0..40

    if due_date_str:
        due = date.fromisoformat(due_date_str)
        days_left = (due - today).days
        if days_left < 0:
            overdue = True
            urgency = 60.0
        elif days_left <= 30:
            overdue = False
            urgency = 60.0 * (1.0 - (days_left / 30.0))
        else:
            overdue = False
            urgency = 10.0 * (1.0 - min(days_left - 30, 90) / 90.0)
    else:
        days_left = None
        overdue = False
        urgency = 10.0

    score = round(max(0.0, urgency) + weight_score, 2)
    if overdue or score >= 70.0:
        label = "critical"
    elif score >= 45.0:
        label = "high"
    elif score >= 25.0:
        label = "medium"
    else:
        label = "low"

    return {
        "days_left": days_left,
        "overdue": overdue,
        "priority_score": score,
        "priority_label": label,
    }


def json_out(payload: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def _ics_unescape(text: str) -> str:
    return (
        text.replace("\\n", "\n")
        .replace("\\N", "\n")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
        .strip()
    )


def _parse_ics_date(raw_value: str) -> str | None:
    value = raw_value.strip()
    if not value:
        return None
    m = re.match(r"^(\d{4})(\d{2})(\d{2})", value)
    if not m:
        return None
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"


def parse_ics_events(ics_text: str) -> list[dict[str, Any]]:
    # RFC 5545 line unfolding
    raw_lines = ics_text.splitlines()
    unfolded: list[str] = []
    for line in raw_lines:
        if line.startswith((" ", "\t")) and unfolded:
            unfolded[-1] += line[1:]
        else:
            unfolded.append(line)

    events: list[dict[str, Any]] = []
    current: dict[str, str] | None = None
    for line in unfolded:
        upper = line.upper()
        if upper == "BEGIN:VEVENT":
            current = {}
            continue
        if upper == "END:VEVENT":
            if current is not None:
                summary = _ics_unescape(current.get("SUMMARY", "")).strip()
                dtstart = _parse_ics_date(current.get("DTSTART", ""))
                if summary or dtstart:
                    events.append(
                        {
                            "uid": current.get("UID", "").strip() or None,
                            "summary": summary or "(Sem título)",
                            "due_date": dtstart,
                            "description": _ics_unescape(current.get("DESCRIPTION", "")) or None,
                            "location": _ics_unescape(current.get("LOCATION", "")) or None,
                        }
                    )
            current = None
            continue
        if current is None or ":" not in line:
            continue
        key_part, value = line.split(":", 1)
        prop_name = key_part.split(";", 1)[0].strip().upper()
        if prop_name in ("UID", "SUMMARY", "DTSTART", "DESCRIPTION", "LOCATION"):
            current[prop_name] = value

    return events


def cmd_add_uc(args: argparse.Namespace, db_path: Path) -> int:
    code = args.code.strip().upper()
    name = args.name.strip()
    if not code or not name:
        return json_out({"ok": False, "error": "code e name são obrigatórios."}, 1)

    ts = now_iso()
    with connect_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO ucs (code, name, semester, ects, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(code) DO UPDATE SET
                name = excluded.name,
                semester = COALESCE(excluded.semester, ucs.semester),
                ects = COALESCE(excluded.ects, ucs.ects),
                notes = COALESCE(excluded.notes, ucs.notes)
            """,
            (code, name, args.semester, args.ects, args.notes, ts),
        )
        row = conn.execute("SELECT * FROM ucs WHERE code = ?", (code,)).fetchone()
    return json_out({"ok": True, "db": str(db_path), "uc": dict(row)})


def cmd_list_ucs(args: argparse.Namespace, db_path: Path) -> int:
    with connect_db(db_path) as conn:
        rows = conn.execute(
            """
            SELECT u.*,
                   COUNT(t.id) AS total_tasks,
                   SUM(CASE WHEN t.status != 'done' THEN 1 ELSE 0 END) AS open_tasks
            FROM ucs u
            LEFT JOIN tasks t ON t.uc_code = u.code
            GROUP BY u.code
            ORDER BY u.code ASC
            """
        ).fetchall()
    ucs = [dict(r) for r in rows]
    return json_out({"ok": True, "db": str(db_path), "count": len(ucs), "ucs": ucs})


def cmd_add_task(args: argparse.Namespace, db_path: Path) -> int:
    due = parse_date(args.due)
    due_str = due.isoformat() if due else None
    uc_code = args.uc.strip().upper() if args.uc else None
    weight = float(args.weight)
    if weight < 0.0 or weight > 100.0:
        return json_out({"ok": False, "error": "weight deve estar entre 0 e 100."}, 1)

    ts = now_iso()
    completed_at = ts if args.status == "done" else None
    with connect_db(db_path) as conn:
        uc_registered = False
        if uc_code:
            uc_registered = (
                conn.execute("SELECT 1 FROM ucs WHERE code = ?", (uc_code,)).fetchone() is not None
            )
        cur = conn.execute(
            """
            INSERT INTO tasks (
                uc_code, title, task_type, due_date, weight, status, notes,
                created_at, updated_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uc_code,
                args.title.strip(),
                args.type,
                due_str,
                weight,
                args.status,
                args.notes,
                ts,
                ts,
                completed_at,
            ),
        )
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
    task = dict(row)
    today = date.today()
    task.update(compute_priority(task["due_date"], task["weight"], task["status"], today))
    return json_out(
        {
            "ok": True,
            "db": str(db_path),
            "uc_registered": uc_registered if uc_code else None,
            "task": task,
        }
    )


def cmd_list_tasks(args: argparse.Namespace, db_path: Path) -> int:
    today = parse_date(args.today) or date.today()
    clauses: list[str] = []
    params: list[Any] = []

    if args.uc:
        clauses.append("t.uc_code = ?")
        params.append(args.uc.strip().upper())
    if args.type:
        clauses.append("t.task_type = ?")
        params.append(args.type)
    if args.status:
        clauses.append("t.status = ?")
        params.append(args.status)
    elif not args.include_done:
        clauses.append("t.status != 'done'")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect_db(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT t.*, u.name AS uc_name
            FROM tasks t
            LEFT JOIN ucs u ON u.code = t.uc_code
            {where_sql}
            """,
            params,
        ).fetchall()

    tasks: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item.update(compute_priority(item["due_date"], item["weight"], item["status"], today))
        tasks.append(item)

    tasks.sort(
        key=lambda x: (
            1 if x["status"] == "done" else 0,
            -x["priority_score"],
            x["due_date"] or "9999-12-31",
            x["id"],
        )
    )
    return json_out(
        {
            "ok": True,
            "db": str(db_path),
            "reference_date": today.isoformat(),
            "count": len(tasks),
            "tasks": tasks,
        }
    )


def cmd_done(args: argparse.Namespace, db_path: Path) -> int:
    ts = now_iso()
    with connect_db(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE tasks
            SET status = 'done', completed_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (ts, ts, args.id),
        )
        if cur.rowcount == 0:
            return json_out({"ok": False, "error": f"Tarefa id={args.id} não encontrada."}, 1)
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (args.id,)).fetchone()
    return json_out({"ok": True, "db": str(db_path), "task": dict(row)})


def cmd_import_ics(args: argparse.Namespace, db_path: Path) -> int:
    ics_path = Path(args.file).expanduser().resolve()
    if not ics_path.is_file():
        return json_out({"ok": False, "error": f"Ficheiro não encontrado: {ics_path}"}, 1)

    text = ics_path.read_text(encoding="utf-8", errors="replace")
    events = parse_ics_events(text)
    uc_code = args.uc.strip().upper() if args.uc else None
    weight = float(args.weight)
    ts = now_iso()

    imported = 0
    skipped = 0
    imported_ids: list[int] = []

    with connect_db(db_path) as conn:
        for ev in events:
            uid = ev["uid"]
            if uid:
                exists = conn.execute(
                    "SELECT id FROM tasks WHERE external_uid = ?", (uid,)
                ).fetchone()
                if exists:
                    skipped += 1
                    continue
            notes_parts = []
            if ev["location"]:
                notes_parts.append(f"Local: {ev['location']}")
            if ev["description"]:
                notes_parts.append(ev["description"])
            notes = "\n".join(notes_parts) if notes_parts else None

            cur = conn.execute(
                """
                INSERT INTO tasks (
                    uc_code, title, task_type, due_date, weight, status, notes,
                    external_uid, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?)
                """,
                (
                    uc_code,
                    ev["summary"],
                    args.type,
                    ev["due_date"],
                    weight,
                    notes,
                    uid,
                    ts,
                    ts,
                ),
            )
            imported += 1
            imported_ids.append(int(cur.lastrowid))

    return json_out(
        {
            "ok": True,
            "db": str(db_path),
            "file": str(ics_path),
            "found": len(events),
            "imported": imported,
            "skipped_duplicates": skipped,
            "imported_ids": imported_ids,
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="uc_cli.py",
        description="Gestor académico local (SQLite + saída JSON).",
    )
    parser.add_argument(
        "--db",
        help=f"Caminho para a base SQLite (omissão: {DEFAULT_DB_PATH} ou $UC_DB_PATH).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add_uc = sub.add_parser("add-uc", help="Adiciona ou atualiza uma UC.")
    p_add_uc.add_argument("--code", required=True, help="Código da UC (ex.: IA, SD, Cripto).")
    p_add_uc.add_argument("--name", required=True, help="Nome da UC.")
    p_add_uc.add_argument("--semester", help="Semestre/ano (ex.: 2026-S1).")
    p_add_uc.add_argument("--ects", type=float, help="Número de ECTS.")
    p_add_uc.add_argument("--notes", help="Notas adicionais.")

    sub.add_parser("list-ucs", help="Lista todas as UCs registadas.")

    p_add_task = sub.add_parser("add-task", help="Adiciona uma entrega, frequência ou exame.")
    p_add_task.add_argument("--uc", help="Código da UC.")
    p_add_task.add_argument("--title", required=True, help="Título da tarefa/avaliação.")
    p_add_task.add_argument(
        "--type", choices=VALID_TASK_TYPES, default="entrega", help="Tipo de tarefa."
    )
    p_add_task.add_argument("--due", help="Data limite (YYYY-MM-DD ou ISO).")
    p_add_task.add_argument("--weight", type=float, default=0.0, help="Peso na nota (0-100).")
    p_add_task.add_argument(
        "--status", choices=VALID_TASK_STATUSES, default="pending", help="Estado inicial."
    )
    p_add_task.add_argument("--notes", help="Notas adicionais.")

    p_list_tasks = sub.add_parser(
        "list-tasks", help="Lista tarefas ordenadas por prioridade (urgência + peso)."
    )
    p_list_tasks.add_argument("--uc", help="Filtrar por código da UC.")
    p_list_tasks.add_argument("--type", choices=VALID_TASK_TYPES, help="Filtrar por tipo.")
    p_list_tasks.add_argument("--status", choices=VALID_TASK_STATUSES, help="Filtrar por estado.")
    p_list_tasks.add_argument(
        "--include-done", action="store_true", help="Incluir tarefas concluídas."
    )
    p_list_tasks.add_argument("--today", help="Data de referência YYYY-MM-DD (testes).")

    p_done = sub.add_parser("done", help="Marca uma tarefa como concluída.")
    p_done.add_argument("--id", type=int, required=True, help="ID da tarefa.")

    p_ics = sub.add_parser("import-ics", help="Importa eventos VEVENT de um ficheiro .ics.")
    p_ics.add_argument("file", help="Caminho para o ficheiro .ics.")
    p_ics.add_argument("--uc", help="Código da UC a associar aos eventos importados.")
    p_ics.add_argument(
        "--type", choices=VALID_TASK_TYPES, default="outro", help="Tipo por omissão."
    )
    p_ics.add_argument("--weight", type=float, default=0.0, help="Peso por omissão (0-100).")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    db_path = resolve_db_path(args.db)

    try:
        if args.command == "add-uc":
            return cmd_add_uc(args, db_path)
        if args.command == "list-ucs":
            return cmd_list_ucs(args, db_path)
        if args.command == "add-task":
            return cmd_add_task(args, db_path)
        if args.command == "list-tasks":
            return cmd_list_tasks(args, db_path)
        if args.command == "done":
            return cmd_done(args, db_path)
        if args.command == "import-ics":
            return cmd_import_ics(args, db_path)
        return json_out({"ok": False, "error": f"Subcomando desconhecido: {args.command}"}, 2)
    except Exception as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())
