#!/usr/bin/env python3
"""Saúde rápida de serviços e ferramentas locais (JSON, stdlib only)."""

from __future__ import annotations
import os

import argparse
import json
import shutil
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PORT_SERVICES = {
    8787: "lockin_bridge",
    8790: "ZeloingConnect",
    8795: "Selo",
    27124: "Obsidian REST API",
}

TOOL_NAMES = (
    "python3",
    "git",
    "gh",
    "brew",
    "pdftotext",
    "pdfinfo",
    "pdfunite",
    "xcodegen",
    "xcodebuild",
    "node",
    "docker",
)

LOCKIN_FEED = Path(os.environ.get("OPENBOT_FEED_DIR", Path(__file__).resolve().parent.parent / "lockin-feed"))
LOCKIN_EXPORT_STATE = Path(os.environ.get("OPENBOT_EXPORT_STATE", Path(__file__).resolve().parent.parent / "lockin-export" / "state_export.json"))


def json_out(payload: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def utc_mtime_iso(path: Path) -> str | None:
    try:
        ts = path.stat().st_mtime
    except OSError:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).replace(microsecond=0).isoformat()


def check_tcp(host: str, port: int, timeout: float = 0.35) -> dict[str, Any]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect((host, port))
        return {"open": True, "latency_ms": None}
    except OSError as exc:
        return {"open": False, "error": exc.__class__.__name__}
    finally:
        sock.close()


def cmd_ports(_args: argparse.Namespace) -> dict[str, Any]:
    results: dict[str, Any] = {}
    any_open = False
    for port, name in PORT_SERVICES.items():
        r = check_tcp("127.0.0.1", port)
        results[str(port)] = {"service": name, **r}
        any_open = any_open or r.get("open", False)
    return {"ok": True, "host": "127.0.0.1", "ports": results, "any_open": any_open}


def cmd_tools(_args: argparse.Namespace) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for name in TOOL_NAMES:
        path = shutil.which(name)
        found[name] = {"available": bool(path), "path": path}
    core = ("python3", "git", "node")
    ok = all(found[n]["available"] for n in core)
    return {"ok": ok, "tools": found}


def cmd_disk(_args: argparse.Namespace) -> dict[str, Any]:
    usage = shutil.disk_usage("/")
    gb = 1024**3
    total = round(usage.total / gb, 2)
    used = round(usage.used / gb, 2)
    free = round(usage.free / gb, 2)
    pct = round((usage.used / usage.total) * 100, 1) if usage.total else 0
    ok = free >= 5.0
    return {
        "ok": ok,
        "mount": "/",
        "total_gb": total,
        "used_gb": used,
        "free_gb": free,
        "used_percent": pct,
    }


def file_meta(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"exists": False, "path": str(path)}
    try:
        st = path.stat()
    except OSError as exc:
        return {"exists": True, "path": str(path), "error": str(exc)}
    return {
        "exists": True,
        "path": str(path),
        "size_bytes": st.st_size,
        "modified_at": utc_mtime_iso(path),
    }


def cmd_feeds(_args: argparse.Namespace) -> dict[str, Any]:
    feed_files: list[dict[str, Any]] = []
    if LOCKIN_FEED.is_dir():
        for p in sorted(LOCKIN_FEED.glob("*.json")):
            feed_files.append(file_meta(p))
    else:
        feed_files.append({"exists": False, "path": str(LOCKIN_FEED), "note": "directory_missing"})
    export = file_meta(LOCKIN_EXPORT_STATE)
    ok = LOCKIN_FEED.is_dir() and any(f.get("exists") for f in feed_files if isinstance(f, dict))
    return {"ok": ok, "lockin_feed_dir": str(LOCKIN_FEED), "feeds": feed_files, "state_export": export}


def cmd_all(args: argparse.Namespace) -> int:
    ports = cmd_ports(args)
    tools = cmd_tools(args)
    disk = cmd_disk(args)
    feeds = cmd_feeds(args)
    ok = tools.get("ok", False) and disk.get("ok", True)
    return json_out(
        {
            "ok": ok,
            "checked_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "ports": ports,
            "tools": tools,
            "disk": disk,
            "feeds": feeds,
        },
        0 if ok else 1,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ops_health.py", description="Saúde local Mac mini (JSON).")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("all", help="Resumo completo (omissão).")
    sub.add_parser("ports")
    sub.add_parser("tools")
    sub.add_parser("disk")
    sub.add_parser("feeds")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command or "all"
    try:
        if command == "all":
            return cmd_all(args)
        if command == "ports":
            return json_out(cmd_ports(args))
        if command == "tools":
            return json_out(cmd_tools(args))
        if command == "disk":
            return json_out(cmd_disk(args))
        if command == "feeds":
            return json_out(cmd_feeds(args))
        return json_out({"ok": False, "error": f"Subcomando desconhecido: {command}"}, 2)
    except Exception as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())