#!/usr/bin/env python3
"""Obsidian vault: leitura/escrita local de notas Markdown (stdlib, JSON)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_SAFE_SUBDIR = "OpenBot"

SECRET_CONTENT_PATTERNS = (
    re.compile(r"BEGIN\s+(RSA\s+)?PRIVATE\s+KEY", re.I),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\bselo_[A-Za-z0-9]{20,}"),
)


def json_out(payload: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def utc_mtime_iso(path: Path) -> str:
    ts = path.stat().st_mtime
    return datetime.fromtimestamp(ts, tz=timezone.utc).replace(microsecond=0).isoformat()


def find_vault_candidates() -> list[Path]:
    home = Path.home()
    candidates: list[Path] = []
    docs = home / "Documents" / "Obsidian Vault"
    if docs.is_dir():
        candidates.append(docs)
    icloud_root = home / "Library" / "Mobile Documents" / "iCloud~md~obsidian" / "Documents"
    if icloud_root.is_dir():
        for child in icloud_root.iterdir():
            if child.is_dir():
                candidates.append(child)
    return candidates


def resolve_vault(cli_vault: str | None) -> Path | None:
    if cli_vault:
        p = Path(cli_vault).expanduser().resolve()
        return p if p.is_dir() else None
    env = os.environ.get("OBSIDIAN_VAULT_PATH")
    if env:
        p = Path(env).expanduser().resolve()
        if p.is_dir():
            return p
    for c in find_vault_candidates():
        if c.is_dir():
            return c
    return None


def contains_secret_text(text: str) -> list[str]:
    hits: list[str] = []
    for pat in SECRET_CONTENT_PATTERNS:
        if pat.search(text):
            hits.append(pat.pattern)
    return hits


def resolve_note_path(
    vault: Path,
    relpath: str,
    *,
    allow_root: bool,
    write: bool,
    subdir: str,
) -> Path:
    rel = relpath.strip().lstrip("/")
    if not rel or ".." in Path(rel).parts:
        raise ValueError("path_traversal")

    if not rel.endswith(".md"):
        rel = f"{rel}.md" if not rel.endswith(".md") else rel

    vault_r = vault.resolve()
    if write and not allow_root:
        base = (vault_r / subdir).resolve()
    elif allow_root:
        base = vault_r
    else:
        base = (vault_r / subdir).resolve()

    target = (base / rel).resolve()
    if not str(target).startswith(str(vault_r)):
        raise ValueError("path_traversal")
    if write and not allow_root and not str(target).startswith(str((vault_r / subdir).resolve())):
        raise ValueError("outside_safe_subdir")
    return target


def cmd_info(args: argparse.Namespace) -> int:
    vault = resolve_vault(args.vault)
    if not vault:
        return json_out({"ok": False, "error": "vault_not_found"}, 1)

    openbot = vault / DEFAULT_SAFE_SUBDIR
    note_count = 0
    if openbot.is_dir():
        note_count = sum(1 for p in openbot.rglob("*.md") if p.is_file())

    top_dirs = sorted([p.name for p in vault.iterdir() if p.is_dir() and not p.name.startswith(".")])
    return json_out(
        {
            "ok": True,
            "vault": str(vault),
            "openbot_notes": note_count,
            "top_level_dirs": top_dirs,
            "safe_subdir": DEFAULT_SAFE_SUBDIR,
        }
    )


def cmd_list(args: argparse.Namespace) -> int:
    vault = resolve_vault(args.vault)
    if not vault:
        return json_out({"ok": False, "error": "vault_not_found"}, 1)

    sub = args.subdir.strip().strip("/")
    base = vault / sub
    if not base.is_dir():
        return json_out({"ok": True, "vault": str(vault), "subdir": sub, "count": 0, "notes": []})

    notes: list[dict[str, Any]] = []
    for path in sorted(base.rglob("*.md")):
        if not path.is_file():
            continue
        rel = path.relative_to(vault).as_posix()
        notes.append(
            {
                "path": rel,
                "size": path.stat().st_size,
                "modified_at": utc_mtime_iso(path),
            }
        )
    return json_out({"ok": True, "vault": str(vault), "subdir": sub, "count": len(notes), "notes": notes})


def cmd_search(args: argparse.Namespace) -> int:
    vault = resolve_vault(args.vault)
    if not vault:
        return json_out({"ok": False, "error": "vault_not_found"}, 1)

    query = args.query.strip().lower()
    if not query:
        return json_out({"ok": False, "error": "query vazia"}, 1)

    sub = args.subdir.strip().strip("/")
    base = vault / sub
    matches: list[dict[str, Any]] = []
    if base.is_dir():
        for path in base.rglob("*.md"):
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for i, line in enumerate(lines, start=1):
                if query in line.lower():
                    excerpt = line.strip()[:240]
                    matches.append(
                        {
                            "path": path.relative_to(vault).as_posix(),
                            "line": i,
                            "excerpt": excerpt,
                        }
                    )
    return json_out(
        {
            "ok": True,
            "vault": str(vault),
            "query": args.query,
            "count": len(matches),
            "matches": matches[:200],
        }
    )


def cmd_read(args: argparse.Namespace) -> int:
    vault = resolve_vault(args.vault)
    if not vault:
        return json_out({"ok": False, "error": "vault_not_found"}, 1)
    try:
        path = resolve_note_path(
            vault,
            args.relpath,
            allow_root=args.allow_root,
            write=False,
            subdir=DEFAULT_SAFE_SUBDIR,
        )
    except ValueError as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)
    if not path.is_file():
        return json_out({"ok": False, "error": "not_found", "path": str(path)}, 1)
    content = path.read_text(encoding="utf-8", errors="replace")
    return json_out(
        {
            "ok": True,
            "vault": str(vault),
            "path": path.relative_to(vault).as_posix(),
            "size": len(content),
            "content": content,
        }
    )


def cmd_write(args: argparse.Namespace) -> int:
    vault = resolve_vault(args.vault)
    if not vault:
        return json_out({"ok": False, "error": "vault_not_found"}, 1)

    content_path = Path(args.content_file).expanduser().resolve()
    if not content_path.is_file():
        return json_out({"ok": False, "error": "content_file_not_found"}, 1)
    content = content_path.read_text(encoding="utf-8", errors="replace")

    secret_hits = contains_secret_text(content)
    if secret_hits:
        return json_out({"ok": False, "error": "secret_pattern_detected", "patterns": secret_hits}, 1)

    try:
        target = resolve_note_path(
            vault,
            args.relpath,
            allow_root=args.allow_root,
            write=True,
            subdir=DEFAULT_SAFE_SUBDIR,
        )
    except ValueError as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)

    exists = target.exists()
    if exists and not args.append and not args.overwrite:
        return json_out({"ok": False, "error": "exists", "path": target.relative_to(vault).as_posix()}, 1)

    target.parent.mkdir(parents=True, exist_ok=True)
    if args.append and exists:
        with target.open("a", encoding="utf-8") as fh:
            if not content.startswith("\n"):
                fh.write("\n")
            fh.write(content)
        mode = "append"
    else:
        target.write_text(content, encoding="utf-8")
        mode = "overwrite" if exists else "create"

    return json_out(
        {
            "ok": True,
            "vault": str(vault),
            "path": target.relative_to(vault).as_posix(),
            "mode": mode,
            "size": target.stat().st_size,
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="obsidian_sync.py", description="Obsidian vault local (JSON).")
    parser.add_argument("--vault", help="Caminho do cofre (ou OBSIDIAN_VAULT_PATH).")
    parser.add_argument(
        "--allow-root",
        action="store_true",
        help="Permite ler/escrever fora de OpenBot/ (ainda bloqueia ..).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("info")

    p_list = sub.add_parser("list")
    p_list.add_argument("--subdir", default=DEFAULT_SAFE_SUBDIR)

    p_search = sub.add_parser("search")
    p_search.add_argument("query")
    p_search.add_argument("--subdir", default=DEFAULT_SAFE_SUBDIR)

    p_read = sub.add_parser("read")
    p_read.add_argument("relpath")

    p_write = sub.add_parser("write")
    p_write.add_argument("relpath")
    p_write.add_argument("--content-file", required=True)
    p_write.add_argument("--append", action="store_true")
    p_write.add_argument("--overwrite", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "info":
            return cmd_info(args)
        if args.command == "list":
            return cmd_list(args)
        if args.command == "search":
            return cmd_search(args)
        if args.command == "read":
            return cmd_read(args)
        if args.command == "write":
            return cmd_write(args)
        return json_out({"ok": False, "error": f"Subcomando desconhecido: {args.command}"}, 2)
    except Exception as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())