#!/usr/bin/env python3
"""Pre-flight e builds iOS (xcodegen/xcodebuild, JSON, stdlib only — sem certificados)."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

P8_DIR = Path.home() / ".appstoreconnect" / "private_keys"


def json_out(payload: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def which(name: str) -> str | None:
    return shutil.which(name)


def resolve_ios_dir(raw: str) -> Path:
    return Path(raw).expanduser().resolve()


def parse_project_yml(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    info: dict[str, Any] = {
        "bundleIdPrefix": None,
        "development_team": None,
        "targets": [],
        "deployment_target_ios": None,
    }
    m = re.search(r"bundleIdPrefix:\s*(\S+)", text)
    if m:
        info["bundleIdPrefix"] = m.group(1).strip("\"'")
    m = re.search(r"DEVELOPMENT_TEAM:\s*(\S+)", text)
    if m:
        info["development_team"] = m.group(1).strip("\"'")
    m = re.search(r"IPHONEOS_DEPLOYMENT_TARGET:\s*\"?([0-9.]+)", text)
    if m:
        info["deployment_target_ios"] = m.group(1)
    targets = re.findall(r"^\s{2}([A-Za-z0-9_]+):\s*$", text, re.MULTILINE)
    # Heuristic: target names at 2-space indent before type/application
    for name in targets:
        if name in ("name", "options", "settings", "schemes", "targets"):
            continue
        block = re.search(rf"^\s{{2}}{re.escape(name)}:\s*\n(.*?)(?=^\s{{2}}\w+:|^\w|\Z)", text, re.MULTILINE | re.DOTALL)
        if block and "type:" in block.group(1):
            info["targets"].append(name)
    if not info["targets"]:
        tm = re.findall(r"^\s{2}([A-Za-z][A-Za-z0-9_]*):\s*\n\s+type:", text, re.MULTILINE)
        info["targets"] = tm
    return info


def list_p8_key_names() -> list[str]:
    if not P8_DIR.is_dir():
        return []
    return sorted([p.name for p in P8_DIR.iterdir() if p.is_file() and p.suffix.lower() == ".p8"])


def run_cmd(cmd: list[str], *, cwd: Path, timeout: int = 3600) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"exitCode": 124, "stdout": "", "stderr": "timeout", "timed_out": True}
    tail = "\n".join((proc.stdout + proc.stderr).splitlines()[-30:])
    return {
        "exitCode": proc.returncode,
        "stdout_lines": len(proc.stdout.splitlines()),
        "stderr_lines": len(proc.stderr.splitlines()),
        "tail": tail,
        "timed_out": False,
    }


def cmd_check(args: argparse.Namespace) -> int:
    ios_dir = resolve_ios_dir(args.ios_dir)
    project_yml = ios_dir / "project.yml"
    xcodeproj = list(ios_dir.glob("*.xcodeproj"))

    payload: dict[str, Any] = {
        "ok": False,
        "ios_dir": str(ios_dir),
        "project_yml": str(project_yml),
        "project_yml_exists": project_yml.is_file(),
        "xcodeproj_found": [p.name for p in xcodeproj],
        "tools": {
            "xcodegen": which("xcodegen"),
            "xcodebuild": which("xcodebuild"),
        },
        "app_store_connect": {
            "p8_dir": str(P8_DIR),
            "p8_dir_exists": P8_DIR.is_dir(),
            "p8_key_count": 0,
            "p8_key_names": [],
        },
        "project": {},
    }

    if project_yml.is_file():
        payload["project"] = parse_project_yml(project_yml)

    names = list_p8_key_names()
    payload["app_store_connect"]["p8_key_count"] = len(names)
    payload["app_store_connect"]["p8_key_names"] = names

    ok = (
        ios_dir.is_dir()
        and payload["project_yml_exists"]
        and bool(payload["tools"]["xcodegen"])
        and bool(payload["tools"]["xcodebuild"])
    )
    payload["ok"] = ok
    return json_out(payload, 0 if ok else 1)


def cmd_generate(args: argparse.Namespace) -> int:
    ios_dir = resolve_ios_dir(args.ios_dir)
    xg = which("xcodegen")
    if not xg:
        return json_out({"ok": False, "error": "missing_binary", "binary": "xcodegen"}, 1)
    if not (ios_dir / "project.yml").is_file():
        return json_out({"ok": False, "error": "project_yml_missing", "dir": str(ios_dir)}, 1)
    result = run_cmd([xg, "generate"], cwd=ios_dir, timeout=120)
    ok = result["exitCode"] == 0
    return json_out({"ok": ok, "ios_dir": str(ios_dir), "command": "xcodegen generate", **result}, 0 if ok else 1)


def find_xcodeproj(ios_dir: Path) -> Path | None:
    projects = sorted(ios_dir.glob("*.xcodeproj"))
    return projects[0] if projects else None


def cmd_test(args: argparse.Namespace) -> int:
    ios_dir = resolve_ios_dir(args.ios_dir)
    xb = which("xcodebuild")
    if not xb:
        return json_out({"ok": False, "error": "missing_binary", "binary": "xcodebuild"}, 1)
    proj = find_xcodeproj(ios_dir)
    if not proj:
        return json_out({"ok": False, "error": "xcodeproj_not_found", "dir": str(ios_dir)}, 1)
    dest = args.destination or "platform=iOS Simulator,name=iPhone 17 Pro"
    cmd = [
        xb,
        "test",
        "-project",
        proj.name,
        "-scheme",
        args.scheme,
        "-destination",
        dest,
        "-quiet",
    ]
    result = run_cmd(cmd, cwd=ios_dir, timeout=1800)
    ok = result["exitCode"] == 0
    return json_out(
        {"ok": ok, "ios_dir": str(ios_dir), "scheme": args.scheme, "destination": dest, **result},
        0 if ok else 1,
    )


def cmd_build(args: argparse.Namespace) -> int:
    ios_dir = resolve_ios_dir(args.ios_dir)
    xb = which("xcodebuild")
    if not xb:
        return json_out({"ok": False, "error": "missing_binary", "binary": "xcodebuild"}, 1)
    proj = find_xcodeproj(ios_dir)
    if not proj:
        return json_out({"ok": False, "error": "xcodeproj_not_found", "dir": str(ios_dir)}, 1)
    cmd = [
        xb,
        "build",
        "-project",
        proj.name,
        "-scheme",
        args.scheme,
        "-configuration",
        args.configuration,
        "-destination",
        "generic/platform=iOS Simulator",
        "-quiet",
    ]
    if args.unsigned:
        cmd.extend(["CODE_SIGNING_ALLOWED=NO"])
    result = run_cmd(cmd, cwd=ios_dir, timeout=1800)
    ok = result["exitCode"] == 0
    return json_out(
        {
            "ok": ok,
            "ios_dir": str(ios_dir),
            "scheme": args.scheme,
            "configuration": args.configuration,
            "unsigned": args.unsigned,
            **result,
        },
        0 if ok else 1,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ios_ship.py", description="Helper iOS build/test (JSON).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Pre-flight sem tocar em certificados.")
    p_check.add_argument("ios_dir")

    p_gen = sub.add_parser("generate", help="xcodegen generate")
    p_gen.add_argument("ios_dir")

    p_test = sub.add_parser("test", help="xcodebuild test")
    p_test.add_argument("ios_dir")
    p_test.add_argument("--scheme", required=True)
    p_test.add_argument("--destination")

    p_build = sub.add_parser("build", help="xcodebuild build")
    p_build.add_argument("ios_dir")
    p_build.add_argument("--scheme", required=True)
    p_build.add_argument("--configuration", default="Debug", choices=["Debug", "Release"])
    p_build.add_argument("--unsigned", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return cmd_check(args)
        if args.command == "generate":
            return cmd_generate(args)
        if args.command == "test":
            return cmd_test(args)
        if args.command == "build":
            return cmd_build(args)
        return json_out({"ok": False, "error": f"Subcomando desconhecido: {args.command}"}, 2)
    except Exception as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())