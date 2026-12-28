#!/usr/bin/env python3
"""Sincronização segura de pastas locais com GitHub (git + gh, JSON, stdlib only)."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any
OPENBOT_CO_AUTHOR = "Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>"

DEFAULT_EXCLUDES = (
    ".env",
    ".env.*",
    "*.p8",
    "*.p12",
    "*.mobileprovision",
    "*.key",
    "build/",
    "DerivedData/",
    "__pycache__/",
    "node_modules/",
    ".DS_Store",
    "data/",
)

SECRET_CONTENT_PATTERNS = (
    re.compile(r"BEGIN\s+(RSA\s+)?PRIVATE\s+KEY", re.I),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\bselo_[A-Za-z0-9]{20,}"),
)

SECRET_NAME_GLOBS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.p8",
    "*.p12",
    "*.key",
    "*.mobileprovision",
    "credentials.json",
    "secrets.json",
)

DEFAULT_GITIGNORE_LINES = """# OpenBot github_sync defaults
.env
.env.*
*.p8
*.p12
*.mobileprovision
*.key
build/
DerivedData/
__pycache__/
node_modules/
.DS_Store
data/
"""


def json_out(payload: dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def run(cmd: list[str], *, cwd: Path | None = None, check: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        check=check,
    )


def redact_remote(url: str) -> str:
    url = url.strip()
    if "@" in url and "://" in url:
        scheme, rest = url.split("://", 1)
        if "@" in rest:
            _, hostpart = rest.rsplit("@", 1)
            return f"{scheme}://***@{hostpart}"
    return url


def which_or_none(name: str) -> str | None:
    return shutil.which(name)


def parse_gh_auth_status(text: str) -> dict[str, Any]:
    logged_in = "Logged in" in text or "✓" in text and "Logged in" in text
    host = None
    account = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("github.com") or line.startswith("https://"):
            host = line.rstrip(":")
        m = re.search(r"account\s+(\S+)", line)
        if m:
            account = m.group(1)
    return {"logged_in": logged_in, "host": host, "account": account}


def load_gitignore_rules(root: Path) -> list[str]:
    rules: list[str] = []
    gi = root / ".gitignore"
    if not gi.is_file():
        return rules
    for line in gi.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        rules.append(line)
    return rules


def path_matches_glob(rel_posix: str, pattern: str) -> bool:
    if pattern.endswith("/"):
        return rel_posix == pattern.rstrip("/") or rel_posix.startswith(pattern)
    return fnmatch.fnmatch(rel_posix, pattern) or fnmatch.fnmatch(Path(rel_posix).name, pattern)


def is_ignored(rel_posix: str, rules: list[str]) -> bool:
    for pat in [*DEFAULT_EXCLUDES, *rules]:
        if path_matches_glob(rel_posix, pat):
            return True
    return False


def is_probably_binary(path: Path) -> bool:
    try:
        chunk = path.read_bytes()[:4096]
    except OSError:
        return False
    return b"\x00" in chunk


def scan_sensitive_content(path: Path) -> list[str]:
    hits: list[str] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return hits
    for pat in SECRET_CONTENT_PATTERNS:
        if pat.search(text):
            hits.append(pat.pattern)
    return hits


def iter_files(root: Path, rules: list[str]) -> list[Path]:
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        if rel_dir == ".":
            rel_dir = ""
        pruned: list[str] = []
        for d in dirnames:
            rel = f"{rel_dir}/{d}".strip("/") if rel_dir else d
            if is_ignored(rel + "/", rules):
                continue
            pruned.append(d)
        dirnames[:] = pruned

        for name in filenames:
            rel = f"{rel_dir}/{name}".strip("/") if rel_dir else name
            if rel.startswith(".git/"):
                continue
            out.append(root / rel)
    return out


def audit_dir(root: Path) -> tuple[dict[str, Any], int]:
    rules = load_gitignore_rules(root)
    sensitive: list[dict[str, Any]] = []
    binaries: list[str] = []
    total_bytes = 0

    for path in iter_files(root, rules):
        rel = path.relative_to(root).as_posix()
        total_bytes += path.stat().st_size
        ignored = is_ignored(rel, rules)

        name_hit = any(path_matches_glob(rel, g) for g in SECRET_NAME_GLOBS)
        content_hits = (
            scan_sensitive_content(path)
            if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip")
            else []
        )
        if name_hit or content_hits:
            sensitive.append(
                {
                    "path": rel,
                    "ignored": ignored,
                    "name_pattern": name_hit,
                    "content_patterns": content_hits,
                }
            )
        if is_probably_binary(path):
            binaries.append(rel)

    unignored_sensitive = [s for s in sensitive if not s["ignored"]]
    ok = len(unignored_sensitive) == 0
    payload = {
        "ok": ok,
        "dir": str(root),
        "total_bytes": total_bytes,
        "sensitive": sensitive,
        "unignored_sensitive": unignored_sensitive,
        "binary_count": len(binaries),
        "binaries_sample": binaries[:50],
    }
    return payload, 0 if ok else 1


def cmd_check(_args: argparse.Namespace) -> int:
    git = which_or_none("git")
    gh = which_or_none("gh")
    payload: dict[str, Any] = {
        "ok": bool(git and gh),
        "git": {"available": bool(git), "path": git},
        "gh": {"available": bool(gh), "path": gh},
    }
    if gh:
        proc = run([gh, "auth", "status"])
        payload["gh"]["auth"] = parse_gh_auth_status(proc.stdout + proc.stderr)
        if proc.returncode != 0 and not payload["gh"]["auth"]["logged_in"]:
            payload["gh"]["auth"]["logged_in"] = False
    else:
        payload["gh"]["auth"] = {"logged_in": False}
    if not payload["ok"]:
        return json_out(payload, 1)
    if not payload["gh"]["auth"].get("logged_in"):
        payload["ok"] = False
        payload["hint"] = "executa: gh auth login"
        return json_out(payload, 1)
    return json_out(payload)


def cmd_audit(args: argparse.Namespace) -> int:
    root = Path(args.dir).expanduser().resolve()
    if not root.is_dir():
        return json_out({"ok": False, "error": f"diretório não encontrado: {root}"}, 1)
    payload, code = audit_dir(root)
    return json_out(payload, code)


def write_safe_gitignore(root: Path) -> None:
    gi = root / ".gitignore"
    if gi.is_file():
        return
    gi.write_text(DEFAULT_GITIGNORE_LINES, encoding="utf-8")


def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    git = which_or_none("git")
    gh = which_or_none("gh")
    if not git or not gh:
        return json_out({"ok": False, "error": "missing_binary", "need": ["git", "gh"]}, 1)

    actions: list[str] = []
    if args.gitignore:
        write_safe_gitignore(root)
        actions.append("wrote_gitignore")

    git_dir = root / ".git"
    if not git_dir.exists():
        proc = run(["git", "init", "-b", args.branch], cwd=root)
        if proc.returncode != 0:
            return json_out({"ok": False, "error": "git_init_failed", "stderr": proc.stderr.strip()}, 1)
        actions.append("git_init")

    remote_url = f"https://github.com/{args.repo}.git"
    proc = run(["git", "remote"], cwd=root)
    remotes = proc.stdout.split()
    if "origin" in remotes:
        run(["git", "remote", "set-url", "origin", remote_url], cwd=root)
        actions.append("remote_updated")
    else:
        run(["git", "remote", "add", "origin", remote_url], cwd=root)
        actions.append("remote_added")

    return json_out(
        {
            "ok": True,
            "dir": str(root),
            "repo": args.repo,
            "branch": args.branch,
            "remote": redact_remote(remote_url),
            "actions": actions,
        }
    )


def cmd_status(args: argparse.Namespace) -> int:
    root = Path(args.dir).expanduser().resolve()
    if not root.is_dir():
        return json_out({"ok": False, "error": f"diretório não encontrado: {root}"}, 1)
    if not (root / ".git").exists():
        return json_out({"ok": False, "error": "not_a_git_repo", "dir": str(root)}, 1)

    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root)
    remote = run(["git", "remote", "-v"], cwd=root)
    status = run(["git", "status", "--porcelain"], cwd=root)
    last = run(["git", "log", "-1", "--pretty=format:%H|%s|%an|%ae"], cwd=root)

    remotes: list[dict[str, str]] = []
    for line in remote.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            remotes.append({"name": parts[0], "url": redact_remote(parts[1]), "op": parts[2].strip("()") if len(parts) > 2 else ""})

    last_commit = None
    if last.returncode == 0 and last.stdout.strip():
        sha, subj, an, ae = (last.stdout + "|||").split("|", 3)[:4]
        last_commit = {"sha": sha, "subject": subj, "author": an, "email": ae}

    modified = [ln for ln in status.stdout.splitlines() if ln.strip()]
    return json_out(
        {
            "ok": True,
            "dir": str(root),
            "branch": branch.stdout.strip(),
            "remotes": remotes,
            "modified": modified,
            "last_commit": last_commit,
        }
    )


def cmd_push(args: argparse.Namespace) -> int:
    root = Path(args.dir).expanduser().resolve()
    if not root.is_dir():
        return json_out({"ok": False, "error": f"diretório não encontrado: {root}"}, 1)

    audit_payload, audit_code = audit_dir(root)
    if audit_code != 0:
        return json_out(audit_payload, audit_code)

    git = which_or_none("git")
    if not git:
        return json_out({"ok": False, "error": "missing_binary", "binary": "git"}, 1)

    message = f"{args.message}\n\n{OPENBOT_CO_AUTHOR}"
    plan = [
        "git add -A",
        f"git commit -m <message>",
        f"git push -u origin {args.branch}",
    ]

    if args.dry_run:
        return json_out(
            {
                "ok": True,
                "dry_run": True,
                "dir": str(root),
                "branch": args.branch,
                "plan": plan,
                "commit_message_preview": message,
                "audit": audit_payload,
            }
        )

    if not (root / ".git").exists():
        return json_out({"ok": False, "error": "not_a_git_repo", "hint": "usa init primeiro"}, 1)

    add = run(["git", "add", "-A"], cwd=root)
    if add.returncode != 0:
        return json_out({"ok": False, "error": "git_add_failed", "stderr": add.stderr.strip()}, 1)

    commit = run(["git", "commit", "-m", message], cwd=root)
    if commit.returncode != 0:
        if "nothing to commit" in (commit.stdout + commit.stderr):
            return json_out({"ok": True, "dir": str(root), "pushed": False, "note": "nothing_to_commit"})
        return json_out({"ok": False, "error": "git_commit_failed", "stderr": commit.stderr.strip()}, 1)

    push = run(["git", "push", "-u", "origin", args.branch], cwd=root)
    if push.returncode != 0:
        return json_out({"ok": False, "error": "git_push_failed", "stderr": push.stderr.strip()}, 1)

    return json_out({"ok": True, "dir": str(root), "branch": args.branch, "pushed": True})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="github_sync.py", description="Sync seguro com GitHub (JSON).")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="Verifica git, gh e autenticação (sem tokens).")

    p_audit = sub.add_parser("audit", help="Audita ficheiros sensíveis antes de push.")
    p_audit.add_argument("dir")

    p_init = sub.add_parser("init", help="Inicializa repo e remote origin.")
    p_init.add_argument("dir")
    p_init.add_argument("--repo", required=True, help="owner/name")
    p_init.add_argument("--branch", default="main")
    p_init.add_argument("--gitignore", action="store_true", help="Cria .gitignore seguro se não existir.")

    p_push = sub.add_parser("push", help="Audit, commit e push.")
    p_push.add_argument("dir")
    p_push.add_argument("--message", required=True)
    p_push.add_argument("--branch", default="main")
    p_push.add_argument("--dry-run", action="store_true")

    p_status = sub.add_parser("status", help="Estado do repositório.")
    p_status.add_argument("dir")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return cmd_check(args)
        if args.command == "audit":
            return cmd_audit(args)
        if args.command == "init":
            return cmd_init(args)
        if args.command == "push":
            return cmd_push(args)
        if args.command == "status":
            return cmd_status(args)
        return json_out({"ok": False, "error": f"Subcomando desconhecido: {args.command}"}, 2)
    except Exception as exc:
        return json_out({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())