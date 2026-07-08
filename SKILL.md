---
name: grepai-code-search
description: Use this skill when locating relevant code in local repositories by behavior, feature, intent, or implementation concept. Prefer it before broad file reads or grep sweeps, especially when semantic search plus reranking can narrow the context for coding, debugging, review, refactoring, or explanation tasks.
---

# GrepAI Code Search

Use `grepai-rerank` as the first pass for local code discovery when a repository
has been initialized with grepai. It runs `grepai search --json`, sends the
candidate snippets to the local reranker, and returns the highest-value code
context. If reranking fails, it falls back to grepai's original ranking.

All scripts are in this skill's `scripts/` directory and are invoked by absolute
path:

- Search: `~/.claude/skills/grepai-code-search/scripts/grepai-rerank`
- Setup:  `~/.claude/skills/grepai-code-search/scripts/grepai-setup`

## Quick Start

From the target repository:

```bash
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "authentication flow"
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "where requests are retried" --limit 8 --candidates 60
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "scheduler startup" --path src/
```

Use `--json` when the result will be consumed by another tool:

```bash
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "cache invalidation" --json
```

## Workflow

1. Confirm the current directory is the repository you intend to search.
2. Run `grepai-rerank "<natural language query>"`.
3. Read the top result paths and snippets before opening files directly.
4. If results are sparse, increase `--candidates` or use a more concrete query
   that includes known identifiers.
5. If grepai is not initialized in the repo (no `.grepai/` directory), run the
   setup helper once:

   ```bash
   ~/.claude/skills/grepai-code-search/scripts/grepai-setup
   ```

   You do **not** need to start `grepai watch` yourself — `grepai-rerank`
   self-heals the watcher on every search (see below).

## Index freshness (automatic)

Each `grepai-rerank` call runs a fast pre-flight (`grepai-ensure-watch`) that
keeps the index fresh at search time: it starts the watcher if it is down,
revives a stale/zombie watcher, and restarts a hung one (index no longer keeping
up with edits). This is best-effort and never blocks the search — if the watcher
can't be revived, the search still runs against the existing index (possibly
stale). Disable with `GREPAI_NO_AUTO_WATCH=1`.

### Operator alerts — ACT ON THESE

If any grepai command prints a line beginning with `GREPAI-ALERT:`, the
embedding/rerank gateway is unreachable. When that happens, the index cannot
refresh and reranking falls back to keyword order, so results may be stale.

**You MUST surface a brief operator notice at the END of your response for that
turn** — e.g.:

> ⚠️ Heads-up: the grepai embedding/rerank gateway was unreachable this turn, so
> code search used a possibly-stale index and reranking fell back to keyword
> order. The index won't refresh until the gateway is back.

Only do this on turns where you actually ran grepai and saw the `GREPAI-ALERT:`
line. Do not fabricate the warning otherwise.

## Search Guidance

Use natural language for behavior:

```bash
grepai-rerank "code that validates user permissions before writes"
```

Mix natural language and identifiers when known:

```bash
grepai-rerank "handleAuth token refresh failure path"
```

Use `--path` to reduce noise in monorepos:

```bash
grepai-rerank "request batching" --path packages/api/
```

## Flags

- `-l, --limit N`       final result count (default 10)
- `-c, --candidates N`  candidates retrieved before reranking (default 50)
- `--path PREFIX`       restrict to a path prefix
- `--json`              machine-readable output

The `source` field in the output is `reranker` when reranking succeeded, or
`grepai` when it fell back to grepai's native order.

## Configuration

All configuration is supplied via environment variables, typically kept in
`~/.config/grepai/embedding.env` (sourced automatically by the launchers). Keep
keys there or in the process environment; never write keys into repo files.

The endpoints point at any OpenAI-compatible gateway that serves an embedding
model and a `/v1/rerank` endpoint (e.g. a LiteLLM proxy in front of local
llama.cpp / vLLM). Defaults assume `http://localhost:4000`.

```bash
# ~/.config/grepai/embedding.env
GREPAI_API_KEY=sk-...
GREPAI_RERANK_ENDPOINT=http://<gateway-host>:<port>/v1/rerank
GREPAI_RERANK_MODEL=bge-reranker-v2-m3
GREPAI_EMBED_ENDPOINT=http://<gateway-host>:<port>/v1   # used by grepai-setup
GREPAI_EMBED_MODEL=qwen3-embedding-8b
GREPAI_BIN=/path/to/grepai-safe                         # optional: override search binary
```

Watcher self-heal knobs (optional):

```bash
GREPAI_NO_AUTO_WATCH=1          # disable the automatic watcher pre-flight
GREPAI_WATCH_STALE_SECS=60      # hang threshold: index lagging edits by more than this
GREPAI_WATCH_WAIT_READY=1       # after (re)starting a watcher, wait for its initial scan
```

See `reference/setup.md` for the full initialization recipe and index management.
