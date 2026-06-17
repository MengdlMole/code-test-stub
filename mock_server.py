from __future__ import annotations

import json
import re
import time
import urllib.parse
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

from stub_core import (
    JsonObject,
    MOCK_RULES_FILE,
    coerce_headers,
    json_response,
    parse_json_body,
    read_json,
    read_request_body,
    upsert_item,
    write_json,
)


def handle_api(handler, route) -> bool:
    if route == ("GET", "/api/mock-rules"):
        json_response(handler, read_json(MOCK_RULES_FILE, []))
        return True
    if route == ("POST", "/api/mock-rules"):
        payload = parse_json_body(handler)
        rules = read_json(MOCK_RULES_FILE, [])
        rule = upsert_item(rules, payload)
        write_json(MOCK_RULES_FILE, rules)
        json_response(handler, rule)
        return True
    if route == ("POST", "/api/mock-rules/delete"):
        payload = parse_json_body(handler)
        rules = [r for r in read_json(MOCK_RULES_FILE, []) if r.get("id") != payload.get("id")]
        write_json(MOCK_RULES_FILE, rules)
        json_response(handler, {"ok": True})
        return True
    return False


def handle_mock_request(handler) -> None:
    body = read_request_body(handler)
    mock_path = normalize_mock_path(handler.path)
    request_id = str(uuid.uuid4())
    rule = find_mock_rule(handler.command, mock_path)
    if not rule:
        json_response(
            handler,
            {
                "error": "No mock rule matched",
                "method": handler.command,
                "path": mock_path,
            },
            status=404,
        )
        return

    pipeline_result = execute_pipeline(rule, handler, body, request_id)
    status = int(rule.get("status", 200))
    headers = coerce_headers(rule.get("headers"))
    rendered_body = render_mock_body(str(rule.get("body", "")), handler, body, request_id, pipeline_result)
    response_bytes = rendered_body.encode("utf-8")
    handler.send_response(status)
    for key, value in headers.items():
        if key.lower() != "content-length":
            handler.send_header(key, value)
    if not any(k.lower() == "content-type" for k in headers):
        handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(response_bytes)))
    handler.end_headers()
    handler.wfile.write(response_bytes)


def normalize_mock_path(raw_path: str) -> str:
    path = urllib.parse.urlparse(raw_path).path
    if path.startswith("/mock"):
        path = path[len("/mock") :]
    if not path:
        path = "/"
    if not path.startswith("/"):
        path = "/" + path
    return path


def find_mock_rule(method: str, path: str) -> JsonObject | None:
    rules = read_json(MOCK_RULES_FILE, [])
    method = method.upper()
    for rule in rules:
        if not rule.get("enabled", True):
            continue
        if str(rule.get("method", "")).upper() == method and rule.get("path") == path:
            return rule
    return None


def execute_pipeline(
    rule: JsonObject,
    handler,
    request_body: bytes,
    request_id: str,
) -> JsonObject:
    steps = normalize_pipeline_steps(rule)
    if not steps:
        return {"enabled": False, "results": [], "steps": {}, "last": None}
    import caller

    collected: list[JsonObject] = []
    by_name: dict[str, JsonObject] = {}
    last: JsonObject | None = None

    for stage in sorted({int(step.get("stage", 1) or 1) for step in steps}):
        stage_steps = [step for step in steps if int(step.get("stage", 1) or 1) == stage]
        context = build_context(handler, request_body, request_id, collected, by_name, last)
        if len(stage_steps) == 1:
            result = execute_pipeline_step(stage_steps[0], context, caller)
            collected.append(result)
            by_name[result["name"]] = result
            last = result
            continue

        with ThreadPoolExecutor(max_workers=min(len(stage_steps), 8)) as executor:
            futures = [executor.submit(execute_pipeline_step, step, context, caller) for step in stage_steps]
            for future in as_completed(futures):
                result = future.result()
                collected.append(result)
                by_name[result["name"]] = result
                last = result

    return {"enabled": True, "results": collected, "steps": by_name, "last": last}


def normalize_pipeline_steps(rule: JsonObject) -> list[JsonObject]:
    pipeline = rule.get("pipeline") if isinstance(rule.get("pipeline"), dict) else {}
    raw_steps = pipeline.get("steps") if isinstance(pipeline.get("steps"), list) else []
    steps = [step for step in raw_steps if isinstance(step, dict) and step.get("enabled", True)]
    if steps:
        return steps

    linkage = rule.get("linkage") if isinstance(rule.get("linkage"), dict) else {}
    if not linkage.get("enabled"):
        return []
    return [
        {
            "enabled": True,
            "name": "linkage",
            "stage": 1,
            "method": linkage.get("method", "GET"),
            "url": linkage.get("url", ""),
            "headers": linkage.get("headers", {}),
            "body": linkage.get("body", ""),
            "signature": linkage.get("signature", {"enabled": False}),
        }
    ]


def execute_pipeline_step(step: JsonObject, context: JsonObject, caller_module) -> JsonObject:
    name = normalize_step_name(str(step.get("name") or "step"))
    request_payload = {
        "method": str(step.get("method") or "GET").upper(),
        "url": render_template(str(step.get("url", "")), context),
        "headers": render_headers(step.get("headers"), context),
        "body": render_template(str(step.get("body", "")), context),
        "signature": step.get("signature") if isinstance(step.get("signature"), dict) else {"enabled": False},
    }
    try:
        response = caller_module.send_outbound_request(request_payload)
        return {"name": name, "ok": bool(response.get("ok")), "request": request_payload, "response": response}
    except Exception as exc:
        return {"name": name, "ok": False, "error": str(exc), "request": request_payload}


def normalize_step_name(name: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip())
    return normalized or "step"


def render_mock_body(
    template: str,
    handler,
    request_body: bytes,
    request_id: str,
    pipeline_result: JsonObject | None = None,
) -> str:
    context = build_context(
        handler,
        request_body,
        request_id,
        pipeline_result.get("results", []) if pipeline_result else [],
        pipeline_result.get("steps", {}) if pipeline_result else {},
        pipeline_result.get("last") if pipeline_result else None,
    )
    return render_template(template, context)


def build_context(
    handler,
    request_body: bytes,
    request_id: str,
    results: list[JsonObject] | None = None,
    steps: dict[str, JsonObject] | None = None,
    last: JsonObject | None = None,
) -> JsonObject:
    parsed = urllib.parse.urlparse(handler.path)
    query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
    headers = {key: value for key, value in handler.headers.items()}
    body_text = request_body.decode("utf-8", errors="replace")
    body_json = parse_json_or_empty(body_text)
    results = results or []
    steps = steps or {}
    pipeline = {"results": results, "steps": steps, "last": last}
    return {
        "mock": {
            "method": handler.command,
            "path": normalize_mock_path(handler.path),
            "query": query,
            "headers": headers,
            "body": body_text,
            "body_json": body_json,
            "timestamp": str(int(time.time())),
            "request_id": request_id,
        },
        "pipeline": pipeline,
        "steps": steps,
        "results": results,
        "last": last,
        # Backward-compatible short names.
        "method": handler.command,
        "path": normalize_mock_path(handler.path),
        "query": query,
        "body": body_text,
        "headers": headers,
        "timestamp": str(int(time.time())),
        "request_id": request_id,
        "link_result": last.get("response") if isinstance(last, dict) else {},
    }


def render_headers(value, context: JsonObject) -> dict[str, str]:
    headers = coerce_headers(value)
    return {key: render_template(text, context) for key, text in headers.items()}


def render_template(template: str, context: JsonObject) -> str:
    def replace(match) -> str:
        expression = match.group(1).strip()
        value = resolve_expression(context, expression)
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        if value is None:
            return ""
        return str(value)

    return re.sub(r"\{\{\s*([^{}]+?)\s*\}\}", replace, template)


def resolve_expression(context: JsonObject, expression: str):
    current = context
    for part in expression.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit():
            index = int(part)
            current = current[index] if index < len(current) else None
        else:
            return None
        if current is None:
            return None
    return current


def parse_json_or_empty(text: str):
    if not text.strip():
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}
