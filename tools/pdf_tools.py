#!/usr/bin/env python3
"""Wrapper JSON sobre poppler (pdftotext, pdfinfo, pdfunite) — stdlib only."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

BINARIES = ("pdftotext", "pdfinfo", "pdfunite")


def json_out(payload: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def missing_binary(name: str) -> int:
    return json_out(
        {
            "ok": False,
            "error": "missing_binary",
            "binary": name,
            "hint": "brew install poppler",
        },
        1,
    )


def require_binary(name: str) -> str | None:
    path = shutil.which(name)
    if not path:
        return None
    return path


def run_capture(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, check=False)


def parse_pdfinfo(text: str) -> dict[str, Any]:
    info: dict[str, Any] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        if key == "Pages":
            try:
                info["pages"] = int(val)
            except ValueError:
                info["pages"] = val
        elif key == "Encrypted":
            info["encrypted"] = val.lower() in ("yes", "true")
        elif key == "File size":
            info["file_size"] = val
        elif key == "Title":
            info["title"] = val
        elif key == "Author":
            info["author"] = val
        elif key == "Creator":
            info["creator"] = val
        elif key == "Producer":
            info["producer"] = val
        elif key == "PDF version":
            info["pdf_version"] = val
        else:
            info[key] = val
    return info


def cmd_check(_args: argparse.Namespace) -> int:
    availability = {name: bool(shutil.which(name)) for name in BINARIES}
    ok = all(availability.values())
    return json_out({"ok": ok, "binaries": availability}, 0 if ok else 1)


def cmd_info(args: argparse.Namespace) -> int:
    pdfinfo = require_binary("pdfinfo")
    if not pdfinfo:
        return missing_binary("pdfinfo")
    path = Path(args.pdf).expanduser().resolve()
    if not path.is_file():
        return json_out({"ok": False, "error": f"ficheiro não encontrado: {path}"}, 1)
    proc = run_capture([pdfinfo, str(path)])
    if proc.returncode != 0:
        return json_out(
            {
                "ok": False,
                "error": "pdfinfo_failed",
                "stderr": proc.stderr.strip() or proc.stdout.strip(),
            },
            1,
        )
    meta = parse_pdfinfo(proc.stdout)
    return json_out(
        {
            "ok": True,
            "path": str(path),
            "size_bytes": path.stat().st_size,
            "info": meta,
            "raw": proc.stdout,
        }
    )


def cmd_text(args: argparse.Namespace) -> int:
    pdftotext = require_binary("pdftotext")
    if not pdftotext:
        return missing_binary("pdftotext")
    path = Path(args.pdf).expanduser().resolve()
    if not path.is_file():
        return json_out({"ok": False, "error": f"ficheiro não encontrado: {path}"}, 1)

    argv = [pdftotext]
    if args.layout:
        argv.append("-layout")
    out_path: Path | None = None
    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        if out_path.exists() and not args.force:
            return json_out({"ok": False, "error": "out_exists", "path": str(out_path)}, 1)
        argv.extend([str(path), str(out_path)])
        proc = run_capture(argv)
        if proc.returncode != 0:
            return json_out({"ok": False, "error": "pdftotext_failed", "stderr": proc.stderr.strip()}, 1)
        text = out_path.read_text(encoding="utf-8", errors="replace")
        return json_out({"ok": True, "path": str(path), "out": str(out_path), "chars": len(text)})

    argv.append(str(path))
    argv.append("-")
    proc = run_capture(argv)
    if proc.returncode != 0:
        return json_out({"ok": False, "error": "pdftotext_failed", "stderr": proc.stderr.strip()}, 1)
    return json_out(
        {
            "ok": True,
            "path": str(path),
            "chars": len(proc.stdout),
            "text": proc.stdout,
        }
    )


def cmd_merge(args: argparse.Namespace) -> int:
    pdfunite = require_binary("pdfunite")
    if not pdfunite:
        return missing_binary("pdfunite")
    out_path = Path(args.out).expanduser().resolve()
    if out_path.exists() and not args.force:
        return json_out({"ok": False, "error": "out_exists", "path": str(out_path)}, 1)

    inputs: list[str] = []
    for raw in args.inputs:
        p = Path(raw).expanduser().resolve()
        if not p.is_file():
            return json_out({"ok": False, "error": f"input não encontrado: {p}"}, 1)
        inputs.append(str(p))

    if len(inputs) < 2:
        return json_out({"ok": False, "error": "merge requer pelo menos 2 PDFs."}, 1)

    argv = [pdfunite, *inputs, str(out_path)]
    proc = run_capture(argv)
    if proc.returncode != 0:
        return json_out({"ok": False, "error": "pdfunite_failed", "stderr": proc.stderr.strip()}, 1)
    return json_out(
        {
            "ok": True,
            "out": str(out_path),
            "inputs": inputs,
            "size_bytes": out_path.stat().st_size if out_path.is_file() else None,
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pdf_tools.py", description="Ferramentas PDF via poppler (JSON).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_info = sub.add_parser("info", help="Metadados via pdfinfo.")
    p_info.add_argument("pdf", help="Ficheiro PDF.")

    p_text = sub.add_parser("text", help="Extrair texto via pdftotext.")
    p_text.add_argument("pdf", help="Ficheiro PDF.")
    p_text.add_argument("--out", help="Gravar texto neste ficheiro.")
    p_text.add_argument("--layout", action="store_true", help="Passa -layout ao pdftotext.")
    p_text.add_argument("--force", action="store_true", help="Sobrescreve --out se existir.")

    p_merge = sub.add_parser("merge", help="Unir PDFs via pdfunite.")
    p_merge.add_argument("--out", required=True, help="PDF de saída.")
    p_merge.add_argument("inputs", nargs="+", help="PDFs de entrada (2+).")
    p_merge.add_argument("--force", action="store_true", help="Sobrescreve saída se existir.")

    sub.add_parser("check", help="Disponibilidade dos binários poppler.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return cmd_check(args)
        if args.command == "info":
            return cmd_info(args)
        if args.command == "text":
            return cmd_text(args)
        if args.command == "merge":
            return cmd_merge(args)
        return json_out({"ok": False, "error": f"Subcomando desconhecido: {args.command}"}, 2)
    except Exception as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())