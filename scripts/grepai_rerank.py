#!/usr/bin/env python3
import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request


DEFAULT_RERANK_ENDPOINT = os.environ.get(
    "GREPAI_RERANK_ENDPOINT", "http://localhost:4000/v1/rerank"
)
DEFAULT_RERANK_MODEL = os.environ.get("GREPAI_RERANK_MODEL", "bge-reranker-v2-m3")

# Reranking is OFF by default. The v2 daemon already returns semantic
# (cosine-ranked) results, and the reranker adds latency + a GPU model for a
# modest top-1 gain, so it is opt-in. Flip GREPAI_RERANK_ENABLED=1 (or
# true/yes/on) — typically in ~/.config/grepai/embedding.env — to turn it back
# on, or use --rerank / --no-rerank to override per call.
_TRUTHY = {"1", "true", "yes", "on"}


def rerank_enabled(cli_override):
    """Resolve the reranker switch: an explicit --rerank/--no-rerank flag wins;
    otherwise GREPAI_RERANK_ENABLED decides; default is disabled."""
    if cli_override is not None:
        return cli_override
    return os.environ.get("GREPAI_RERANK_ENABLED", "0").strip().lower() in _TRUTHY


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run grepai semantic search, then rerank candidates with a remote reranker."
    )
    parser.add_argument("query", help="Natural language search query")
    parser.add_argument("-l", "--limit", type=int, default=10, help="Final result count")
    parser.add_argument(
        "-c",
        "--candidates",
        type=int,
        default=50,
        help="Number of grepai candidates to retrieve before reranking",
    )
    parser.add_argument("--path", help="Optional path prefix filter passed to grepai")
    parser.add_argument("--workspace", help="Optional grepai workspace")
    parser.add_argument(
        "--project",
        action="append",
        default=[],
        help="Optional grepai project filter; can be repeated",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    rr = parser.add_mutually_exclusive_group()
    rr.add_argument(
        "--rerank",
        dest="rerank",
        action="store_true",
        default=None,
        help="Force reranking on for this call (default: GREPAI_RERANK_ENABLED, off)",
    )
    rr.add_argument(
        "--no-rerank",
        dest="rerank",
        action="store_false",
        help="Force reranking off for this call",
    )
    return parser.parse_args()


def run_grepai(args):
    grepai_bin = os.environ.get("GREPAI_BIN") or shutil.which("grepai-safe") or "grepai"
    cmd = [grepai_bin, "search", args.query, "--json", "-n", str(args.candidates)]
    if args.path:
        cmd.extend(["--path", args.path])
    if args.workspace:
        cmd.extend(["--workspace", args.workspace])
    for project in args.project:
        cmd.extend(["--project", project])

    proc = subprocess.run(cmd, text=True, capture_output=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr or proc.stdout)
        raise SystemExit(proc.returncode)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        sys.stderr.write(f"grepai did not return valid JSON: {exc}\n")
        sys.stderr.write(proc.stdout[:2000])
        raise SystemExit(2)
    return normalize_results(payload)


def normalize_results(payload):
    if isinstance(payload, list):
        results = payload
    elif isinstance(payload, dict):
        for key in ("results", "matches", "chunks", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                results = value
                break
        else:
            results = []
    else:
        results = []

    normalized = []
    for index, item in enumerate(results):
        if not isinstance(item, dict):
            continue
        normalized.append({"_grepai_index": index, **item})
    return normalized


def first_present(item, keys, default=""):
    for key in keys:
        value = item.get(key)
        if value is not None and value != "":
            return value
    return default


def document_for(item):
    path = first_present(item, ("path", "file", "file_path", "filename"))
    lines = first_present(item, ("lines", "line_range", "range"))
    start = first_present(item, ("line", "start_line", "line_start"))
    end = first_present(item, ("end_line", "line_end"))
    text = first_present(item, ("content", "text", "snippet", "chunk", "body"))
    if not text:
        text = json.dumps(item, sort_keys=True)

    location = path
    if lines:
        location = f"{location}:{lines}" if location else str(lines)
    elif start:
        location = f"{location}:{start}" if location else str(start)
        if end and end != start:
            location = f"{location}-{end}"

    return f"{location}\n{text}" if location else text


def rerank(query, results):
    api_key = os.environ.get("GREPAI_API_KEY")
    if not api_key:
        raise RuntimeError("GREPAI_API_KEY is not set")

    endpoint = os.environ.get("GREPAI_RERANK_ENDPOINT", DEFAULT_RERANK_ENDPOINT)
    model = os.environ.get("GREPAI_RERANK_MODEL", DEFAULT_RERANK_MODEL)
    payload = {
        "model": model,
        "query": query,
        "documents": [document_for(item) for item in results],
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"reranker HTTP {exc.code}: {detail[:500]}") from exc

    reranked = []
    for row in data.get("results", []):
        if not isinstance(row, dict) or "index" not in row:
            continue
        index = row["index"]
        if isinstance(index, int) and 0 <= index < len(results):
            score = row.get("relevance_score", row.get("score", 0))
            reranked.append({**results[index], "_rerank_score": score})

    reranked.sort(key=lambda item: item.get("_rerank_score", 0), reverse=True)
    return reranked


def location_for(item):
    path = first_present(item, ("path", "file", "file_path", "filename"), "<unknown>")
    start = first_present(item, ("line", "start_line", "line_start"))
    end = first_present(item, ("end_line", "line_end"))
    lines = first_present(item, ("lines", "line_range", "range"))
    if lines:
        return f"{path}:{lines}"
    if start:
        if end and end != start:
            return f"{path}:{start}-{end}"
        return f"{path}:{start}"
    return str(path)


def content_for(item):
    return str(first_present(item, ("content", "text", "snippet", "chunk", "body")))


def emit_text(query, results, source):
    print(f"query: {query}")
    print(f"source: {source}")
    for rank, item in enumerate(results, 1):
        score = item.get("_rerank_score", item.get("score", item.get("similarity", "")))
        score_text = f" score={score:.6f}" if isinstance(score, (int, float)) else ""
        print(f"\n{rank}. {location_for(item)}{score_text}")
        text = content_for(item).strip()
        if text:
            print(text[:4000])


def emit_json(query, results, source):
    print(json.dumps({"query": query, "source": source, "results": results}, indent=2))


def main():
    args = parse_args()
    results = run_grepai(args)
    if not results:
        emit_json(args.query, [], "grepai") if args.json else emit_text(args.query, [], "grepai")
        return

    # Reranker disabled (the default): return grepai's native semantic order.
    if not rerank_enabled(args.rerank):
        final = results[: max(args.limit, 0)]
        emit_json(args.query, final, "grepai") if args.json else emit_text(args.query, final, "grepai")
        return

    source = "reranker"
    try:
        ranked = rerank(args.query, results)
        if not ranked:
            raise RuntimeError("reranker returned no usable results")
    except Exception as exc:
        sys.stderr.write(f"warning: rerank unavailable, using grepai order: {exc}\n")
        ranked = results
        source = "grepai"

    final = ranked[: max(args.limit, 0)]
    emit_json(args.query, final, source) if args.json else emit_text(args.query, final, source)


if __name__ == "__main__":
    main()
