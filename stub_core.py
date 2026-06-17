from __future__ import annotations

import json
import os
import time
import uuid
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any


HOST = "127.0.0.1"
PORT = int(os.environ.get("CODE_TEST_STUB_PORT", "8765"))
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"
PROFILES_FILE = DATA_DIR / "profiles.json"
MOCK_RULES_FILE = DATA_DIR / "mock_rules.json"

JsonObject = dict[str, Any]


def ensure_data_files() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not PROFILES_FILE.exists():
        write_json(
            PROFILES_FILE,
            [
                {
                    "id": "sample-local-get",
                    "name": "Local mock GET",
                    "method": "GET",
                    "url": f"http://{HOST}:{PORT}/mock/hello?name=Codex",
                    "headers": {"Accept": "application/json"},
                    "body": "",
                    "signature": {
                        "enabled": False,
                        "secret": "",
                        "header": "X-Signature",
                        "methodId": "hmac_sha256_hex",
                        "target": "header",
                        "bodyField": "signature",
                        "contentTemplate": "{{method}}\n{{path}}\n{{body}}",
                        "params": {},
                        "bodyFields": {
                            "enabled": False,
                            "fields": [],
                            "separator": "&",
                            "itemTemplate": "{{key}}={{value}}",
                            "skipMissing": False,
                        },
                        "timestamp": {
                            "enabled": False,
                            "field": "timestamp",
                            "format": "unix",
                        },
                    },
                }
            ],
        )
    if not MOCK_RULES_FILE.exists():
        write_json(
            MOCK_RULES_FILE,
            [
                {
                    "id": "sample-hello",
                    "enabled": True,
                    "method": "GET",
                    "path": "/hello",
                    "status": 200,
                    "headers": {"Content-Type": "application/json"},
                    "body": '{\n  "message": "hello from mock server",\n  "query": {{query}}\n}',
                    "pipeline": {"steps": []},
                }
            ],
        )


def read_json(path: Path, fallback: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return fallback
    except json.JSONDecodeError:
        backup = path.with_suffix(path.suffix + f".broken-{int(time.time())}")
        path.replace(backup)
        write_json(path, fallback)
        return fallback


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def read_request_body(handler: BaseHTTPRequestHandler) -> bytes:
    length = int(handler.headers.get("Content-Length") or 0)
    return handler.rfile.read(length) if length > 0 else b""


def parse_json_body(handler: BaseHTTPRequestHandler) -> JsonObject:
    raw = read_request_body(handler)
    if not raw:
        return {}
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON body: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("JSON body must be an object")
    return parsed


def json_response(
    handler: BaseHTTPRequestHandler,
    payload: Any,
    status: int = 200,
    headers: dict[str, str] | None = None,
) -> None:
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    for key, value in (headers or {}).items():
        handler.send_header(key, value)
    handler.end_headers()
    handler.wfile.write(body)


def coerce_headers(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {str(k): str(v) for k, v in value.items() if str(k).strip()}


def upsert_item(items: list[JsonObject], payload: JsonObject) -> JsonObject:
    item = dict(payload)
    item["id"] = str(item.get("id") or uuid.uuid4())
    for index, existing in enumerate(items):
        if existing.get("id") == item["id"]:
            items[index] = item
            return item
    items.append(item)
    return item
