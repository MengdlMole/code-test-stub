from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

import signature_methods
from stub_core import (
    JsonObject,
    PROFILES_FILE,
    coerce_headers,
    json_response,
    parse_json_body,
    read_json,
    upsert_item,
    write_json,
)


def handle_api(handler, route) -> bool:
    if route == ("GET", "/api/profiles"):
        json_response(handler, read_json(PROFILES_FILE, []))
        return True
    if route == ("POST", "/api/profiles"):
        payload = parse_json_body(handler)
        profiles = read_json(PROFILES_FILE, [])
        profile = upsert_item(profiles, payload)
        write_json(PROFILES_FILE, profiles)
        json_response(handler, profile)
        return True
    if route == ("POST", "/api/profiles/delete"):
        payload = parse_json_body(handler)
        profiles = [p for p in read_json(PROFILES_FILE, []) if p.get("id") != payload.get("id")]
        write_json(PROFILES_FILE, profiles)
        json_response(handler, {"ok": True})
        return True
    if route == ("POST", "/api/send-request"):
        payload = parse_json_body(handler)
        json_response(handler, send_outbound_request(payload))
        return True
    if route == ("GET", "/api/signature-methods"):
        json_response(handler, signature_methods.available_methods())
        return True
    if route == ("POST", "/api/generate-signature"):
        payload = parse_json_body(handler)
        result = generate_signature_preview(payload)
        json_response(handler, result)
        return True
    return False


def send_outbound_request(payload: JsonObject) -> JsonObject:
    method = str(payload.get("method", "GET")).upper()
    if method not in {"GET", "POST"}:
        raise ValueError("Only GET and POST are supported")

    url = str(payload.get("url", "")).strip()
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must start with http:// or https://")

    headers = coerce_headers(payload.get("headers"))
    body_text = str(payload.get("body", ""))
    signature = payload.get("signature") if isinstance(payload.get("signature"), dict) else {}
    if signature.get("enabled"):
        body_text = signature_methods.apply_signature(headers, body_text, signature, payload)

    data = body_text.encode("utf-8") if method == "POST" else None
    if method == "POST" and not any(k.lower() == "content-type" for k in headers):
        headers["Content-Type"] = "application/json; charset=utf-8"

    request = urllib.request.Request(url=url, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            response_body = response.read()
            return {
                "ok": True,
                "status": response.status,
                "reason": response.reason,
                "elapsedMs": elapsed_ms(started),
                "headers": dict(response.headers.items()),
                "body": decode_response_body(response_body),
            }
    except urllib.error.HTTPError as exc:
        response_body = exc.read()
        return {
            "ok": False,
            "status": exc.code,
            "reason": exc.reason,
            "elapsedMs": elapsed_ms(started),
            "headers": dict(exc.headers.items()),
            "body": decode_response_body(response_body),
        }


def generate_signature_preview(payload: JsonObject) -> JsonObject:
    headers = coerce_headers(payload.get("headers"))
    body_text = str(payload.get("body", ""))
    signature = payload.get("signature") if isinstance(payload.get("signature"), dict) else {}
    if not signature.get("enabled"):
        return {"enabled": False, "headers": headers, "body": body_text, "signature": ""}
    updated_body = signature_methods.apply_body_timestamp(body_text, signature)
    value = signature_methods.generate_signature(
        signature,
        {**payload, "headers": headers, "body": updated_body},
    )
    if str(signature.get("target") or "header") == "body":
        field = str(signature.get("bodyField") or "signature")
        updated_body = signature_methods.put_json_field(updated_body, field, value)
    else:
        header_name = str(signature.get("header", "X-Signature")).strip() or "X-Signature"
        headers[header_name] = value
    return {"enabled": True, "headers": headers, "body": updated_body, "signature": value}


def elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)


def decode_response_body(data: bytes) -> JsonObject:
    text = data.decode("utf-8", errors="replace")
    try:
        return {"type": "json", "value": json.loads(text), "raw": text}
    except json.JSONDecodeError:
        return {"type": "text", "value": text, "raw": text}
