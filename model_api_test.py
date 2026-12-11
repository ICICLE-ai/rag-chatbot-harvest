#!/usr/bin/env python3
"""Tests the model-service API on its own (no websocket, no frontend).

Uses only the Python standard library, so it runs anywhere:

    python model_api_test.py
    python model_api_test.py --chat-id 4
    python model_api_test.py --base-url http://localhost:18002 --model nrp-gpt-oss

Exit code is 0 if every check passes, 1 otherwise.
"""
import argparse
import json
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

RESULTS = []  # (name, ok, detail)


def call(base, method, path, body=None, timeout=180):
    """Returns (http_status, parsed_json_or_text, seconds)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode()
            status = resp.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        status = e.code
    except Exception as e:  # connection refused, timeout, ...
        return 0, f"{type(e).__name__}: {e}", time.perf_counter() - start
    elapsed = time.perf_counter() - start
    try:
        return status, json.loads(raw), elapsed
    except ValueError:
        return status, raw, elapsed


def generate(base, model, message, chat_id=None, max_new_tokens=None, **extra):
    body = {
        "request_id": f"apitest-{uuid.uuid4().hex[:10]}",
        "model_key": model,
        "current_message": message,
    }
    if chat_id is not None:
        body["chat_id"] = chat_id
    if max_new_tokens is not None:
        body["generation_config"] = {"max_new_tokens": max_new_tokens, "temperature": 0.2}
    body.update(extra)
    return call(base, "POST", "/generate", body)


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:18002")
    ap.add_argument("--model", default="nrp-gemma-small")
    ap.add_argument("--chat-id", type=int, default=None,
                    help="an existing chat with messages, to test history")
    ap.add_argument("--alias-from", default="qwen-2.5-1.5b",
                    help="old model key that MODEL_ALIASES should map (use '' to skip)")
    ap.add_argument("--parallel", type=int, default=6)
    args = ap.parse_args()
    base = args.base_url.rstrip("/")

    print(f"Testing {base} with model {args.model}\n")

    # ---- 1. service is up ---------------------------------------------------
    print("1. Basics")
    status, body, _ = call(base, "GET", "/health")
    check("GET /health returns 200", status == 200, f"status={status}")
    if status == 0:
        print(f"\nCannot reach {base}: {body}")
        print("Is the model-service running? Try: docker compose ps")
        return 1

    # ---- 2. model list ------------------------------------------------------
    status, body, _ = call(base, "GET", "/models")
    models = body.get("models", {}) if isinstance(body, dict) else {}
    check("GET /models returns 200 with a model list", status == 200 and bool(models))
    check(f"/models lists {args.model}", args.model in models)
    check("/models has a default_model", isinstance(body, dict) and bool(body.get("default_model")))
    dump = json.dumps(body)
    check("/models leaks no keys or URLs", not re.search(r"sk-|https?://|api[_-]?key", dump, re.I))

    # ---- 3. a normal reply --------------------------------------------------
    print("\n2. Generation")
    status, body, secs = generate(base, args.model, "Say hello in five words.")
    ok = status == 200 and isinstance(body, dict) and body.get("status") == "success"
    check("POST /generate returns a reply", ok,
          f"{secs:.1f}s" if ok else f"status={status} body={str(body)[:160]}")
    if ok:
        check("reply text is not empty", bool(body["text"].strip()))
        check("usage has token counts", (body["usage"]["input_tokens"] or 0) > 0
              and (body["usage"]["output_tokens"] or 0) > 0, str(body["usage"]))
        check("response echoes the request_id and model_key",
              body["model_key"] == args.model and body["request_id"].startswith("apitest-"))
        check("short prompt answered in under 15 seconds", secs < 15, f"{secs:.1f}s")
        check("thinking is off (under 100 output tokens)",
              (body["usage"]["output_tokens"] or 0) < 100, f"{body['usage']['output_tokens']} tokens")

    status, body, _ = generate(base, args.model, "Reply with the single word: pong", max_new_tokens=16)
    check("explicit generation_config accepted",
          status == 200 and body.get("status") == "success")

    # ---- 4. old model key alias --------------------------------------------
    if args.alias_from:
        status, body, _ = generate(base, args.alias_from, "Say hi.")
        check(f"old key '{args.alias_from}' is mapped (MODEL_ALIASES)",
              status == 200 and body.get("status") == "success"
              and body.get("model_key") != args.alias_from,
              f"served by {body.get('model_key')}" if isinstance(body, dict) else str(body)[:100])

    # ---- 5. bad input is handled -------------------------------------------
    print("\n3. Bad input")
    status, body, _ = call(base, "POST", "/generate", {"request_id": "x"})
    check("missing fields -> HTTP 422", status == 422, f"status={status}")

    status, body, _ = generate(base, "no-such-model", "hi")
    check("unknown model -> clean error, not a crash",
          status == 200 and body.get("status") == "error"
          and "unsupported" in (body.get("error") or "").lower(),
          (body.get("error") or "")[:80] if isinstance(body, dict) else str(body)[:80])

    status, body, _ = generate(base, "gemma-3-4b", "hi")
    check("disabled model -> clean error",
          status == 200 and body.get("status") == "error"
          and "disabled" in (body.get("error") or "").lower())

    status, body, _ = generate(base, args.model, "")
    check("empty message -> no server crash (no 5xx)", 0 < status < 500,
          f"status={status} result={body.get('status') if isinstance(body, dict) else body}")

    status, body, secs = generate(base, args.model, "Summarize this in one word: " + ("wheat field " * 2500))
    check("large input (~30k characters) handled",
          status == 200 and body.get("status") == "success",
          f"{secs:.1f}s" if isinstance(body, dict) and body.get("status") == "success"
          else str(body)[:120])

    # ---- 6. several requests at once ---------------------------------------
    print(f"\n4. Concurrency ({args.parallel} requests at once)")

    def one(i):
        s, b, t = generate(base, args.model, f"Reply with the number {i}.", max_new_tokens=16)
        return s == 200 and isinstance(b, dict) and b.get("status") == "success", t

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        outcomes = list(pool.map(one, range(args.parallel)))
    wall = time.perf_counter() - t0
    good = sum(1 for ok, _ in outcomes if ok)
    lat = [t for _, t in outcomes]
    check(f"all {args.parallel} parallel requests succeed", good == args.parallel,
          f"{good}/{args.parallel}, slowest {max(lat):.1f}s, median {statistics.median(lat):.1f}s, wall {wall:.1f}s")

    # ---- 7. history ---------------------------------------------------------
    print("\n5. Chat history")
    if args.chat_id is None:
        print("  (skipped: pass --chat-id <id> of a chat that has messages)")
    else:
        status, body, secs = generate(
            base, args.model, "What was my first message in this conversation?", chat_id=args.chat_id)
        ok = status == 200 and isinstance(body, dict) and body.get("status") == "success"
        check(f"/generate with chat_id={args.chat_id} succeeds", ok,
              str(body)[:120] if not ok else f"{secs:.1f}s")
        if ok:
            print(f"     model said: {body['text'][:200]!r}")
            check("input tokens include history (more than a bare prompt)",
                  (body["usage"]["input_tokens"] or 0) > 40, f"{body['usage']['input_tokens']} input tokens")

    # ---- summary ------------------------------------------------------------
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    for name, _, detail in failed:
        print(f"  FAILED: {name}  {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())