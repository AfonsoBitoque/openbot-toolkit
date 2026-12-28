#!/usr/bin/env python3
"""Validação de feeds JSON Zeloing (stdlib, JSON) — alinhado com store.py e FeedModels.swift."""

from __future__ import annotations
import os

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_FEED_DIR = Path(os.environ.get("OPENBOT_FEED_DIR", Path(__file__).resolve().parent.parent / "lockin-feed"))

FEED_FILES = (
    "agents_tasks.json",
    "briefing_daily.json",
    "coach_nudges.json",
    "studies_weekly.json",
)

# Espelha `ZeloingConnect/store.py` → `_legacy_feed_needs_migration`
REQUIRED_TOP_LEVEL: dict[str, tuple[str, ...]] = {
    "agents_tasks.json": ("generatedAt", "dayKey", "isExampleData", "tasks"),
    "briefing_daily.json": ("generatedAt", "dayKey", "isExampleData", "audioSummarySeconds", "sections"),
    "coach_nudges.json": ("generatedAt", "dayKey", "isExampleData", "nudges"),
    "studies_weekly.json": ("generatedAt", "weekLabel", "isExampleData", "courses", "readings", "srsCards"),
}

COACH_SEVERITIES = frozenset({"info", "warn", "celebrate"})

ISO_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)


def json_out(payload: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def infer_feed_name(path: Path) -> str | None:
    name = path.name
    if name in REQUIRED_TOP_LEVEL:
        return name
    return None


def legacy_feed_issues(name: str, raw: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if "version" in raw:
        errors.append("legacy_field:version")
    if "tracks" in raw and "courses" not in raw:
        errors.append("legacy_field:tracks_without_courses")
    for key in REQUIRED_TOP_LEVEL.get(name, ()):
        if key not in raw:
            errors.append(f"missing_top_level:{key}")
    return errors


def parse_iso8601(value: Any, field: str, errors: list[str]) -> None:
    if not isinstance(value, str) or not ISO_RE.match(value):
        errors.append(f"{field}:invalid_iso8601")
        return
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        errors.append(f"{field}:invalid_iso8601")


def require_bool(value: Any, field: str, errors: list[str]) -> None:
    if not isinstance(value, bool):
        errors.append(f"{field}:expected_bool")


def require_int(value: Any, field: str, errors: list[str]) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        errors.append(f"{field}:expected_int")


def require_str(value: Any, field: str, errors: list[str]) -> None:
    if not isinstance(value, str):
        errors.append(f"{field}:expected_string")


def require_list(value: Any, field: str, errors: list[str]) -> None:
    if not isinstance(value, list):
        errors.append(f"{field}:expected_array")


def validate_agent_task(item: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(item, dict):
        errors.append(f"{prefix}:expected_object")
        return
    for key in (
        "id",
        "agent",
        "area",
        "title",
        "notes",
        "estimatedMinutes",
        "priority",
        "dueLabel",
        "isCompleted",
    ):
        if key not in item:
            errors.append(f"{prefix}.missing:{key}")
    if "estimatedMinutes" in item:
        require_int(item["estimatedMinutes"], f"{prefix}.estimatedMinutes", errors)
    if "isCompleted" in item:
        require_bool(item["isCompleted"], f"{prefix}.isCompleted", errors)


def validate_coach_nudge(item: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(item, dict):
        errors.append(f"{prefix}:expected_object")
        return
    for key in ("id", "agent", "severity", "title", "message", "suggestedAction", "pillar", "dismissed"):
        if key not in item:
            errors.append(f"{prefix}.missing:{key}")
    if isinstance(item.get("severity"), str) and item["severity"] not in COACH_SEVERITIES:
        errors.append(f"{prefix}.severity:invalid_enum")
    if "dismissed" in item:
        require_bool(item["dismissed"], f"{prefix}.dismissed", errors)


def validate_briefing_section(item: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(item, dict):
        errors.append(f"{prefix}:expected_object")
        return
    for key in ("id", "slug", "title", "subtitle", "accentHex", "items"):
        if key not in item:
            errors.append(f"{prefix}.missing:{key}")
    require_list(item.get("items"), f"{prefix}.items", errors)
    if isinstance(item.get("items"), list):
        for i, bi in enumerate(item["items"]):
            validate_briefing_item(bi, f"{prefix}.items[{i}]", errors)


def validate_briefing_item(item: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(item, dict):
        errors.append(f"{prefix}:expected_object")
        return
    for key in ("id", "headline", "whyItMatters", "readMinutes", "tag"):
        if key not in item:
            errors.append(f"{prefix}.missing:{key}")
    if "readMinutes" in item:
        require_int(item["readMinutes"], f"{prefix}.readMinutes", errors)


def validate_course(item: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(item, dict):
        errors.append(f"{prefix}:expected_object")
        return
    for key in ("id", "code", "name", "progress", "nextDeadline"):
        if key not in item:
            errors.append(f"{prefix}.missing:{key}")
    if "progress" in item and not isinstance(item["progress"], (int, float)):
        errors.append(f"{prefix}.progress:expected_number")


def validate_reading(item: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(item, dict):
        errors.append(f"{prefix}:expected_object")
        return
    for key in ("id", "title", "source", "summary", "readingMinutes", "completed"):
        if key not in item:
            errors.append(f"{prefix}.missing:{key}")
    if "readingMinutes" in item:
        require_int(item["readingMinutes"], f"{prefix}.readingMinutes", errors)
    if "completed" in item:
        require_bool(item["completed"], f"{prefix}.completed", errors)


def validate_srs(item: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(item, dict):
        errors.append(f"{prefix}:expected_object")
        return
    for key in ("id", "course", "front", "back", "dueToday"):
        if key not in item:
            errors.append(f"{prefix}.missing:{key}")
    if "dueToday" in item:
        require_bool(item["dueToday"], f"{prefix}.dueToday", errors)


def validate_feed_payload(name: str, raw: Any) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(raw, dict):
        return {
            "ok": False,
            "feed": name,
            "errors": ["root:expected_object"],
            "itemCount": 0,
            "isExampleData": None,
        }

    errors.extend(legacy_feed_issues(name, raw))

    if "generatedAt" in raw:
        parse_iso8601(raw.get("generatedAt"), "generatedAt", errors)
    if "isExampleData" in raw:
        require_bool(raw.get("isExampleData"), "isExampleData", errors)

    item_count = 0
    if name == "agents_tasks.json":
        require_list(raw.get("tasks"), "tasks", errors)
        if isinstance(raw.get("tasks"), list):
            item_count = len(raw["tasks"])
            for i, t in enumerate(raw["tasks"]):
                validate_agent_task(t, f"tasks[{i}]", errors)
    elif name == "coach_nudges.json":
        require_list(raw.get("nudges"), "nudges", errors)
        if isinstance(raw.get("nudges"), list):
            item_count = len(raw["nudges"])
            for i, n in enumerate(raw["nudges"]):
                validate_coach_nudge(n, f"nudges[{i}]", errors)
    elif name == "briefing_daily.json":
        if "audioSummarySeconds" in raw:
            require_int(raw["audioSummarySeconds"], "audioSummarySeconds", errors)
        require_list(raw.get("sections"), "sections", errors)
        if isinstance(raw.get("sections"), list):
            item_count = sum(
                len(s.get("items", [])) for s in raw["sections"] if isinstance(s, dict)
            )
            for i, s in enumerate(raw["sections"]):
                validate_briefing_section(s, f"sections[{i}]", errors)
    elif name == "studies_weekly.json":
        for key in ("courses", "readings", "srsCards"):
            require_list(raw.get(key), key, errors)
        if isinstance(raw.get("courses"), list):
            for i, c in enumerate(raw["courses"]):
                validate_course(c, f"courses[{i}]", errors)
        if isinstance(raw.get("readings"), list):
            for i, r in enumerate(raw["readings"]):
                validate_reading(r, f"readings[{i}]", errors)
        if isinstance(raw.get("srsCards"), list):
            for i, c in enumerate(raw["srsCards"]):
                validate_srs(c, f"srsCards[{i}]", errors)
        item_count = (
            (len(raw["courses"]) if isinstance(raw.get("courses"), list) else 0)
            + (len(raw["readings"]) if isinstance(raw.get("readings"), list) else 0)
            + (len(raw["srsCards"]) if isinstance(raw.get("srsCards"), list) else 0)
        )

    ok = len(errors) == 0
    return {
        "ok": ok,
        "feed": name,
        "errors": errors,
        "itemCount": item_count,
        "isExampleData": raw.get("isExampleData"),
    }


def load_json_file(path: Path) -> tuple[Any | None, list[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, [f"read_error:{exc}"]
    try:
        return json.loads(text), []
    except json.JSONDecodeError as exc:
        return None, [f"json_parse:{exc.msg}"]


def validate_file(path: Path, feed_name: str | None = None) -> dict[str, Any]:
    name = feed_name or infer_feed_name(path)
    if not name:
        return {
            "ok": False,
            "path": str(path),
            "errors": ["unknown_feed_type"],
            "itemCount": 0,
            "isExampleData": None,
        }
    raw, load_errors = load_json_file(path)
    size = path.stat().st_size if path.is_file() else 0
    if load_errors:
        return {
            "ok": False,
            "path": str(path),
            "feed": name,
            "sizeBytes": size,
            "errors": load_errors,
            "itemCount": 0,
            "isExampleData": None,
        }
    result = validate_feed_payload(name, raw)
    result["path"] = str(path)
    result["sizeBytes"] = size
    return result


def feed_summary_fields(raw: dict[str, Any], name: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "isExampleData": raw.get("isExampleData"),
        "generatedAt": raw.get("generatedAt"),
    }
    if name == "studies_weekly.json":
        out["weekLabel"] = raw.get("weekLabel")
        out["counts"] = {
            "courses": len(raw.get("courses") or []) if isinstance(raw.get("courses"), list) else None,
            "readings": len(raw.get("readings") or []) if isinstance(raw.get("readings"), list) else None,
            "srsCards": len(raw.get("srsCards") or []) if isinstance(raw.get("srsCards"), list) else None,
        }
    else:
        out["dayKey"] = raw.get("dayKey")
        key = {"agents_tasks.json": "tasks", "coach_nudges.json": "nudges", "briefing_daily.json": "sections"}.get(name)
        if key:
            val = raw.get(key)
            out["count"] = len(val) if isinstance(val, list) else None
    return out


def cmd_validate(args: argparse.Namespace) -> int:
    feed_dir = Path(args.dir).expanduser().resolve()
    files: list[Path] = [feed_dir / n for n in FEED_FILES]
    reports: list[dict[str, Any]] = []
    all_ok = True
    for fp in files:
        rep = validate_file(fp)
        reports.append(rep)
        all_ok = all_ok and rep.get("ok", False)
    return json_out({"ok": all_ok, "dir": str(feed_dir), "feeds": reports}, 0 if all_ok else 1)


def cmd_check_file(args: argparse.Namespace) -> int:
    path = Path(args.path).expanduser().resolve()
    name = args.type
    if name and name not in REQUIRED_TOP_LEVEL:
        return json_out({"ok": False, "error": f"type inválido: {name}"}, 1)
    if not name:
        name = infer_feed_name(path)
    rep = validate_file(path, name)
    return json_out(rep, 0 if rep.get("ok") else 1)


def cmd_summary(args: argparse.Namespace) -> int:
    feed_dir = Path(args.dir).expanduser().resolve()
    summaries: list[dict[str, Any]] = []
    for n in FEED_FILES:
        fp = feed_dir / n
        entry: dict[str, Any] = {"feed": n, "path": str(fp), "exists": fp.is_file()}
        if fp.is_file():
            raw, errs = load_json_file(fp)
            entry["sizeBytes"] = fp.stat().st_size
            if errs:
                entry["ok"] = False
                entry["errors"] = errs
            elif isinstance(raw, dict):
                entry["ok"] = len(legacy_feed_issues(n, raw)) == 0
                entry.update(feed_summary_fields(raw, n))
            else:
                entry["ok"] = False
                entry["errors"] = ["root:expected_object"]
        else:
            entry["ok"] = False
        summaries.append(entry)
    ok = all(s.get("ok") for s in summaries if s.get("exists"))
    return json_out({"ok": ok, "dir": str(feed_dir), "summaries": summaries}, 0 if ok else 1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zeloing_feeds.py", description="Validação feeds Zeloing (JSON).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Valida os 4 feeds padrão.")
    p_val.add_argument("--dir", default=str(DEFAULT_FEED_DIR))

    p_chk = sub.add_parser("check-file", help="Valida um ficheiro.")
    p_chk.add_argument("path")
    p_chk.add_argument("--type", choices=list(REQUIRED_TOP_LEVEL.keys()))

    p_sum = sub.add_parser("summary", help="Resumo curto dos feeds.")
    p_sum.add_argument("--dir", default=str(DEFAULT_FEED_DIR))
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            return cmd_validate(args)
        if args.command == "check-file":
            return cmd_check_file(args)
        if args.command == "summary":
            return cmd_summary(args)
        return json_out({"ok": False, "error": f"Subcomando desconhecido: {args.command}"}, 2)
    except Exception as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())