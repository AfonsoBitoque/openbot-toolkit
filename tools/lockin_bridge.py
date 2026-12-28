#!/usr/bin/env python3
"""Lock-In Bridge — servidor HTTP local (stdlib) para sync LockInHoje na rede de casa.

Feeds (GET): OpenBot/Shared/lockin-feed/
Export (POST): OpenBot/Shared/lockin-export/state_export.json
Pedidos (POST/GET): OpenBot/Shared/lockin-requests/queue.json

Python 3.11+, sem dependências externas.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import uuid
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

FEEDS_DIR = Path(os.environ.get("OPENBOT_FEED_DIR", Path(__file__).resolve().parent.parent / "lockin-feed"))
EXPORT_DIR = Path(os.environ.get("OPENBOT_EXPORT_DIR", Path(__file__).resolve().parent.parent / "lockin-export"))
REQUESTS_DIR = Path(os.environ.get("OPENBOT_REQUESTS_DIR", Path(__file__).resolve().parent.parent / "lockin-requests"))
QUEUE_PATH = REQUESTS_DIR / "queue.json"
TOKEN_PATH = Path.home() / ".config" / "lockin-bridge" / "token"
QUEUE_LOCK = threading.Lock()

ALLOWED_FEEDS = frozenset(
    {
        "agents_tasks.json",
        "studies_weekly.json",
        "briefing_daily.json",
        "coach_nudges.json",
    }
)

MAX_EXPORT_BYTES = 5 * 1024 * 1024
MAX_REQUEST_BYTES = 50 * 1024
MAX_REQUESTS_LIST = 20

ALLOWED_REQUEST_TYPES = frozenset({"track", "workout", "nutrition", "news", "custom"})
ALLOWED_STATUS_UPDATES = frozenset({"working", "done", "error"})

DATE_SNAPSHOT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUEST_ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_token_file() -> str | None:
    try:
        raw = TOKEN_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return raw if raw else None


def auth_required(no_auth_flag: bool) -> bool:
    if no_auth_flag:
        return False
    return read_token_file() is not None


def check_bearer(handler: BaseHTTPRequestHandler, required: bool) -> bool:
    if not required:
        return True
    expected = read_token_file()
    if not expected:
        return True
    auth = handler.headers.get("Authorization", "")
    prefix = "Bearer "
    if not auth.startswith(prefix) or auth[len(prefix) :] != expected:
        handler.send_error(HTTPStatus.UNAUTHORIZED, "Token inválido ou em falta")
        return False
    return True


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def atomic_write_json(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def feeds_version_iso() -> str | None:
    latest: float | None = None
    for name in ALLOWED_FEEDS:
        path = FEEDS_DIR / name
        if not path.is_file():
            continue
        mtime = path.stat().st_mtime
        if latest is None or mtime > latest:
            latest = mtime
    if latest is None:
        return None
    return (
        datetime.fromtimestamp(latest, tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def ensure_queue_file() -> None:
    REQUESTS_DIR.mkdir(parents=True, exist_ok=True)
    if not QUEUE_PATH.is_file():
        atomic_write_json(
            QUEUE_PATH,
            json.dumps({"requests": []}, ensure_ascii=False, indent=2).encode("utf-8"),
        )


def load_queue() -> dict[str, Any]:
    ensure_queue_file()
    try:
        data = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"requests": []}
    if not isinstance(data, dict):
        return {"requests": []}
    requests = data.get("requests")
    if not isinstance(requests, list):
        return {"requests": []}
    return {"requests": requests}


def save_queue(payload: dict[str, Any]) -> None:
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    atomic_write_json(QUEUE_PATH, body)


def read_json_body(handler: BaseHTTPRequestHandler, max_bytes: int) -> dict[str, Any] | None:
    length = int(handler.headers.get("Content-Length", "0") or "0")
    if length <= 0:
        handler.send_error(HTTPStatus.BAD_REQUEST, "Corpo vazio")
        return None
    if length > max_bytes:
        handler.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Corpo demasiado grande")
        return None
    raw = handler.rfile.read(length)
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        handler.send_error(HTTPStatus.BAD_REQUEST, "JSON inválido")
        return None
    if not isinstance(parsed, dict):
        handler.send_error(HTTPStatus.BAD_REQUEST, "JSON deve ser um objeto")
        return None
    return parsed


class LockInBridgeHandler(BaseHTTPRequestHandler):
    server_version = "LockInBridge/1.1"
    require_auth = False

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

    def do_GET(self) -> None:
        if not check_bearer(self, self.require_auth):
            return
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/health":
            feeds = sorted(
                name
                for name in ALLOWED_FEEDS
                if (FEEDS_DIR / name).is_file()
            )
            json_response(
                self,
                HTTPStatus.OK,
                {"ok": True, "feeds": feeds, "time": utc_now_iso()},
            )
            return

        feed_match = re.fullmatch(r"/feed/(.+\.json)", path)
        if feed_match:
            name = feed_match.group(1)
            if name not in ALLOWED_FEEDS or ".." in name or "/" in name:
                self.send_error(HTTPStatus.NOT_FOUND, "Feed não permitido")
                return
            file_path = (FEEDS_DIR / name).resolve()
            try:
                file_path.relative_to(FEEDS_DIR.resolve())
            except ValueError:
                self.send_error(HTTPStatus.NOT_FOUND, "Feed não encontrado")
                return
            if not file_path.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "Ficheiro em falta")
                return
            data = file_path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/requests":
            with QUEUE_LOCK:
                queue = load_queue()
            requests = queue.get("requests", [])
            if isinstance(requests, list):
                sorted_reqs = sorted(
                    (r for r in requests if isinstance(r, dict)),
                    key=lambda r: str(r.get("createdAt", "")),
                    reverse=True,
                )[:MAX_REQUESTS_LIST]
            else:
                sorted_reqs = []
            json_response(
                self,
                HTTPStatus.OK,
                {
                    "ok": True,
                    "feedsVersion": feeds_version_iso(),
                    "requests": sorted_reqs,
                },
            )
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Rota desconhecida")

    def do_POST(self) -> None:
        if not check_bearer(self, self.require_auth):
            return
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/export":
            self._handle_export()
            return
        if path == "/request":
            self._handle_create_request()
            return
        status_match = re.fullmatch(r"/request/([^/]+)/status", path)
        if status_match:
            self._handle_request_status(status_match.group(1))
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Rota desconhecida")

    def _handle_export(self) -> None:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            self.send_error(HTTPStatus.BAD_REQUEST, "Corpo vazio")
            return
        if length > MAX_EXPORT_BYTES:
            self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Export > 5 MB")
            return

        raw = self.rfile.read(length)
        try:
            parsed_json = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_error(HTTPStatus.BAD_REQUEST, "JSON inválido")
            return

        if not isinstance(parsed_json, (dict, list)):
            self.send_error(HTTPStatus.BAD_REQUEST, "JSON deve ser objeto ou array")
            return

        canonical = json.dumps(parsed_json, ensure_ascii=False, indent=2).encode("utf-8")
        saved_at = utc_now_iso()
        main_path = EXPORT_DIR / "state_export.json"
        atomic_write_json(main_path, canonical)

        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        snapshot_path = EXPORT_DIR / f"state_export_{day}.json"
        if not snapshot_path.exists():
            atomic_write_json(snapshot_path, canonical)

        json_response(
            self,
            HTTPStatus.OK,
            {"ok": True, "savedAt": saved_at, "bytes": len(canonical)},
        )

    def _handle_create_request(self) -> None:
        body = read_json_body(self, MAX_REQUEST_BYTES)
        if body is None:
            return

        req_type = body.get("type")
        prompt = body.get("prompt")
        depth = body.get("depth", "standard")

        if not isinstance(req_type, str) or req_type not in ALLOWED_REQUEST_TYPES:
            self.send_error(HTTPStatus.BAD_REQUEST, "type inválido")
            return
        if not isinstance(prompt, str) or not prompt.strip():
            self.send_error(HTTPStatus.BAD_REQUEST, "prompt obrigatório")
            return
        if len(prompt.encode("utf-8")) > 16_000:
            self.send_error(HTTPStatus.BAD_REQUEST, "prompt demasiado longo")
            return
        if not isinstance(depth, str) or not depth.strip():
            self.send_error(HTTPStatus.BAD_REQUEST, "depth inválido")
            return
        if len(depth.encode("utf-8")) > 64:
            self.send_error(HTTPStatus.BAD_REQUEST, "depth demasiado longo")
            return

        created_at = utc_now_iso()
        item: dict[str, Any] = {
            "id": str(uuid.uuid4()),
            "type": req_type,
            "prompt": prompt.strip(),
            "depth": depth.strip(),
            "status": "pending",
            "createdAt": created_at,
        }

        with QUEUE_LOCK:
            queue = load_queue()
            requests = queue.setdefault("requests", [])
            if not isinstance(requests, list):
                requests = []
                queue["requests"] = requests
            requests.append(item)
            save_queue(queue)

        json_response(self, HTTPStatus.OK, {"ok": True, "request": item})

    def _handle_request_status(self, request_id: str) -> None:
        if not REQUEST_ID_RE.fullmatch(request_id):
            self.send_error(HTTPStatus.BAD_REQUEST, "id inválido")
            return

        body = read_json_body(self, MAX_REQUEST_BYTES)
        if body is None:
            return

        status = body.get("status")
        summary = body.get("summary", "")

        if not isinstance(status, str) or status not in ALLOWED_STATUS_UPDATES:
            self.send_error(HTTPStatus.BAD_REQUEST, "status inválido")
            return
        if summary is not None and not isinstance(summary, str):
            self.send_error(HTTPStatus.BAD_REQUEST, "summary inválido")
            return
        if isinstance(summary, str) and len(summary.encode("utf-8")) > 8_000:
            self.send_error(HTTPStatus.BAD_REQUEST, "summary demasiado longo")
            return

        updated_at = utc_now_iso()
        with QUEUE_LOCK:
            queue = load_queue()
            requests = queue.get("requests", [])
            if not isinstance(requests, list):
                self.send_error(HTTPStatus.NOT_FOUND, "Fila inválida")
                return
            for entry in requests:
                if isinstance(entry, dict) and entry.get("id") == request_id:
                    entry["status"] = status
                    entry["updatedAt"] = updated_at
                    if summary:
                        entry["summary"] = summary.strip()
                    save_queue(queue)
                    json_response(
                        self,
                        HTTPStatus.OK,
                        {"ok": True, "request": entry},
                    )
                    return

        self.send_error(HTTPStatus.NOT_FOUND, "Pedido não encontrado")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lock-In Bridge (HTTP local para LockInHoje)")
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Interface de escuta (predefinição: 0.0.0.0)",
    )
    parser.add_argument("--port", type=int, default=8787, help="Porta TCP (predefinição: 8787)")
    parser.add_argument(
        "--no-auth",
        action="store_true",
        help="Ignorar token mesmo que exista ficheiro em ~/.config/lockin-bridge/token",
    )
    parser.add_argument(
        "--auth",
        action="store_true",
        help="Exigir Bearer token (falha ao arrancar se o ficheiro de token não existir)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if not FEEDS_DIR.is_dir():
        print(f"Erro: pasta de feeds em falta: {FEEDS_DIR}", file=sys.stderr)
        return 1

    token = read_token_file()
    if args.auth and not token:
        print(
            f"Erro: --auth ativo mas token em falta ({TOKEN_PATH})",
            file=sys.stderr,
        )
        return 1

    require = auth_required(args.no_auth)
    if args.auth:
        require = True

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    ensure_queue_file()

    handler_class = LockInBridgeHandler
    handler_class.require_auth = require

    httpd = ThreadingHTTPServer((args.host, args.port), handler_class)
    mode = "bearer" if require else "no-auth"
    print(
        json.dumps(
            {
                "ok": True,
                "listening": f"http://{args.host}:{args.port}",
                "authMode": mode,
                "tokenFile": str(TOKEN_PATH),
                "feedsDir": str(FEEDS_DIR),
                "exportDir": str(EXPORT_DIR),
                "requestsQueue": str(QUEUE_PATH),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())