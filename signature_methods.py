from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import urllib.parse
from datetime import datetime
from dataclasses import dataclass
from typing import Callable

from stub_core import JsonObject


@dataclass(frozen=True)
class SignatureMethod:
    id: str
    name: str
    description: str
    handler: Callable[[JsonObject], str]


def available_methods() -> list[JsonObject]:
    return [
        {"id": item.id, "name": item.name, "description": item.description}
        for item in SIGNATURE_METHODS.values()
    ]


def generate_signature(signature: JsonObject, request: JsonObject) -> str:
    method_id = str(signature.get("methodId") or "hmac_sha256_hex")
    method = SIGNATURE_METHODS.get(method_id)
    if method is None:
        raise ValueError(f"Unknown signature method: {method_id}")
    context = build_context(signature, request)
    return method.handler(context)


def apply_signature(headers: dict[str, str], body_text: str, signature: JsonObject, request: JsonObject) -> str:
    body_text = apply_body_timestamp(body_text, signature)
    value = generate_signature(signature, {**request, "headers": headers, "body": body_text})
    target = str(signature.get("target") or "header")
    if target == "body":
        field = str(signature.get("bodyField") or "signature")
        body_text = put_json_field(body_text, field, value)
    else:
        header_name = str(signature.get("header", "X-Signature")).strip() or "X-Signature"
        headers[header_name] = value
    return body_text


def build_context(signature: JsonObject, request: JsonObject) -> JsonObject:
    url = str(request.get("url", ""))
    parsed = urllib.parse.urlparse(url)
    path_with_query = parsed.path or "/"
    if parsed.query:
        path_with_query += "?" + parsed.query

    headers = request.get("headers") if isinstance(request.get("headers"), dict) else {}
    body = str(request.get("body", ""))
    secret = str(signature.get("secret", ""))
    content_template = str(signature.get("contentTemplate") or "{{method}}\n{{path}}\n{{body}}")
    params = signature.get("params") if isinstance(signature.get("params"), dict) else {}
    body_json = parse_json_or_empty(body)
    query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)

    values = {
        "method": str(request.get("method", "GET")).upper(),
        "url": url,
        "path": path_with_query,
        "path_only": parsed.path or "/",
        "query": json.dumps(query, ensure_ascii=False, separators=(",", ":")),
        "body": body,
        "body_json": canonical_json(body_json),
        "headers_json": canonical_json(headers),
        "secret": secret,
        "timestamp": str(int(time.time())),
    }
    for key, value in params.items():
        values[f"param:{key}"] = str(value)

    body_fields = signature.get("bodyFields") if isinstance(signature.get("bodyFields"), dict) else {}
    if body_fields.get("enabled"):
        content = assemble_body_fields(body_json, body_fields)
    else:
        content = render_template(content_template, values)
    return {
        "content": content,
        "secret": secret,
        "request": request,
        "signature": signature,
        "params": params,
        "values": values,
    }


def apply_body_timestamp(body_text: str, signature: JsonObject) -> str:
    timestamp = signature.get("timestamp") if isinstance(signature.get("timestamp"), dict) else {}
    if not timestamp.get("enabled"):
        return body_text
    field = str(timestamp.get("field") or "timestamp").strip()
    if not field:
        return body_text
    value = format_timestamp(str(timestamp.get("format") or "unix"))
    return put_json_field(body_text, field, value)


def format_timestamp(pattern: str) -> str:
    now = datetime.now()
    normalized = pattern.strip()
    if normalized == "YYYYMMDDMMSS":
        return f"{now.year:04d}{now.month:02d}{now.day:02d}{now.minute:02d}{now.second:02d}"
    if normalized == "YYYYMMDDHHMMSS":
        return f"{now.year:04d}{now.month:02d}{now.day:02d}{now.hour:02d}{now.minute:02d}{now.second:02d}"
    if normalized in {"unix", "seconds", "timestamp"}:
        return str(int(time.time()))
    if normalized in {"unix_ms", "milliseconds", "timestamp_ms"}:
        return str(int(time.time() * 1000))
    replacements = {
        "YYYY": f"{now.year:04d}",
        "YY": f"{now.year % 100:02d}",
        "MM": f"{now.month:02d}",
        "DD": f"{now.day:02d}",
        "HH": f"{now.hour:02d}",
        "mm": f"{now.minute:02d}",
        "SS": f"{now.second:02d}",
    }
    rendered = normalized
    for key, value in replacements.items():
        rendered = rendered.replace(key, value)
    return rendered


def assemble_body_fields(body_json, body_fields: JsonObject) -> str:
    if not isinstance(body_json, dict):
        raise ValueError("Body field signature requires a JSON object body")
    fields = body_fields.get("fields") if isinstance(body_fields.get("fields"), list) else []
    separator = str(body_fields.get("separator", "&"))
    item_template = str(body_fields.get("itemTemplate") or "{{key}}={{value}}")
    skip_missing = bool(body_fields.get("skipMissing", False))
    parts = []
    for field in fields:
        key = str(field)
        value = get_json_path(body_json, key)
        if value is None and skip_missing:
            continue
        value_text = stringify_field_value(value)
        parts.append(
            item_template.replace("{{key}}", key).replace("{{value}}", value_text)
        )
    return separator.join(parts)


def stringify_field_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return canonical_json(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def render_template(template: str, values: dict[str, str]) -> str:
    rendered = template
    for key, value in values.items():
        rendered = rendered.replace("{{" + key + "}}", value)
    return rendered


def put_json_field(body_text: str, field: str, value: str) -> str:
    body = parse_json_or_empty(body_text)
    if not isinstance(body, dict):
        raise ValueError("Body signature target requires a JSON object body")
    set_json_path(body, field, value)
    return json.dumps(body, ensure_ascii=False, indent=2)


def get_json_path(value, path: str):
    current = value
    for part in path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit():
            index = int(part)
            current = current[index] if index < len(current) else None
        else:
            return None
    return current


def set_json_path(body: dict, path: str, value) -> None:
    parts = [part for part in path.split(".") if part]
    if not parts:
        return
    current = body
    for part in parts[:-1]:
        next_value = current.get(part)
        if not isinstance(next_value, dict):
            next_value = {}
            current[part] = next_value
        current = next_value
    current[parts[-1]] = value


def parse_json_or_empty(text: str):
    if not text.strip():
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def hmac_sha256_hex(context: JsonObject) -> str:
    return hmac_digest(context, hashlib.sha256, "hex")


def hmac_sha256_base64(context: JsonObject) -> str:
    return hmac_digest(context, hashlib.sha256, "base64")


def hmac_md5_hex(context: JsonObject) -> str:
    return hmac_digest(context, hashlib.md5, "hex")


def sha256_hex(context: JsonObject) -> str:
    return hashlib.sha256(str(context["content"]).encode("utf-8")).hexdigest()


def md5_hex(context: JsonObject) -> str:
    return hashlib.md5(str(context["content"]).encode("utf-8")).hexdigest()


def bearer_token(context: JsonObject) -> str:
    return "Bearer " + str(context["secret"])


def hmac_digest(context: JsonObject, digestmod, encoding: str) -> str:
    secret = str(context["secret"])
    if not secret:
        raise ValueError("Signature secret is required")
    digest = hmac.new(
        secret.encode("utf-8"),
        str(context["content"]).encode("utf-8"),
        digestmod,
    )
    if encoding == "base64":
        return base64.b64encode(digest.digest()).decode("ascii")
    return digest.hexdigest()


# Add custom methods here, then register them in SIGNATURE_METHODS.
# Each function receives a context with: content, secret, request, signature, params, values.
SIGNATURE_METHODS: dict[str, SignatureMethod] = {
    "hmac_sha256_hex": SignatureMethod(
        "hmac_sha256_hex",
        "HMAC-SHA256 Hex",
        "HMAC-SHA256 over the assembled content, returned as hex.",
        hmac_sha256_hex,
    ),
    "hmac_sha256_base64": SignatureMethod(
        "hmac_sha256_base64",
        "HMAC-SHA256 Base64",
        "HMAC-SHA256 over the assembled content, returned as base64.",
        hmac_sha256_base64,
    ),
    "hmac_md5_hex": SignatureMethod(
        "hmac_md5_hex",
        "HMAC-MD5 Hex",
        "HMAC-MD5 over the assembled content, returned as hex.",
        hmac_md5_hex,
    ),
    "sha256_hex": SignatureMethod(
        "sha256_hex",
        "SHA256 Hex",
        "SHA256 over the assembled content, returned as hex.",
        sha256_hex,
    ),
    "md5_hex": SignatureMethod(
        "md5_hex",
        "MD5 Hex",
        "MD5 over the assembled content, returned as hex.",
        md5_hex,
    ),
    "bearer_token": SignatureMethod(
        "bearer_token",
        "Bearer Token",
        "Returns 'Bearer ' plus the secret, useful for Authorization headers.",
        bearer_token,
    ),
}
