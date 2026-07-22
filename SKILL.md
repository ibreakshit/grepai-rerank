---
name: grepai-code-search
description: Use this skill when locating relevant code in local repositories by behavior, feature, intent, or implementation concept — including when the code might live in ANOTHER repo on this machine ("where else is X used", cross-repo refactors, prior art). Prefer it before broad file reads or grep sweeps.
---

# GrepAI Code Search

Two commands cover local code discovery:

- **One repo** (the one you're working in): `grepai-rerank` — semantic search
  over the current repo. (Reranking is **off by default** — the v2 daemon
  already returns cosine-ranked results; the wrapper is a thin semantic-search
  front end unless you opt in. See the switch below.)
- **Every repo on this machine**: `grepai search-all` — one query fanned out
  across all daemon-registered repos/worktrees, merged by score, each hit
  tagged with its repo.

## Choosing the command

Use `grepai search-all` (not the per-repo search) whenever the answer may live
outside the current repo:

- "Where else is this function/pattern/API used?"
- Cross-repo refactors or impact analysis (e.g. a shared config, env var, or
  protocol touched by several projects)
- Finding prior art: "have we implemented something like X anywhere?"
- You don't know which repo owns the behavior

```bash
grepai search-all "how container agents are spawned" --json
grepai search-all "retry backoff for embedding requests" --limit 15
```

Hits are tagged with their repo root. Scores are comparable across repos (one
host-global embedder). Skipped (broken) and stale repos are reported — mention
them if results look incomplete. Isolation note: per-repo search can never
leak other repos; cross-repo results happen only through this explicit
command.

For everything scoped to the current repo, use the reranked search:

```bash
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "authentication flow"
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "where requests are retried" --limit 8 --candidates 60
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "scheduler startup" --path src/
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "cache invalidation" --json   # machine-readable
```

Call graphs (callers/callees of a symbol) are `grepai trace callers|callees|graph <symbol> --json` —
see the repo's CLAUDE.md for usage.

## Workflow

1. Decide scope: current repo → `grepai-rerank`; possibly elsewhere →
   `grepai search-all`.
2. Read the top result paths and snippets before opening files directly.
3. If results are sparse, increase `--candidates` (rerank) / `--limit`, or add
   known identifiers to the query.
4. New repo without `.grepai/`? Run the setup helper once:
   `~/.claude/skills/grepai-code-search/scripts/grepai-setup`

## Index freshness

**engine:v2 repos (the normal case on this machine): freshness is automatic.**
The grepaid host daemon watches every registered repo and reindexes changed
files within seconds. Do not start watchers; `grepai daemon status` shows
daemon health, `grepai status` shows per-repo freshness. A "index may be
stale" note on search output means reconciliation is still catching up — the
results are still usable.

Legacy v1 repos only: each `grepai-rerank` call searches first, then revives
the per-repo watcher afterward (`grepai-ensure-watch`) so the index is fresh
for next time. It detects v2 repos and does nothing there. Disable entirely
with `GREPAI_NO_AUTO_WATCH=1`.

### Operator alerts — ACT ON THESE

If any grepai command prints a line beginning with `GREPAI-ALERT:`, the
embedding/rerank gateway is unreachable: reranking falls back to keyword order
and (v1 repos) the index cannot refresh. **Surface a brief operator notice at
the END of your response for that turn**, e.g.:

> ⚠️ Heads-up: the grepai embedding/rerank gateway was unreachable this turn;
> code search used keyword-order results and may be stale.

Only on turns where you actually saw the `GREPAI-ALERT:` line. A search that
HANGS (>15s) usually means the local embedder is GPU-starved by another model
— report that too rather than retrying in a loop.

## Search Guidance

Natural language for behavior; mix in identifiers when known:

```bash
grepai-rerank "code that validates user permissions before writes"
grepai-rerank "handleAuth token refresh failure path"
grepai-rerank "request batching" --path packages/api/   # reduce monorepo noise
```

## Flags (grepai-rerank)

- `-l, --limit N`       final result count (default 10)
- `-c, --candidates N`  candidates retrieved before reranking (default 50)
- `--path PREFIX`       restrict to a path prefix
- `--json`              machine-readable output

`source` in the output is `grepai` for the daemon's native order (the default,
reranker off) or `reranker` when reranking is enabled and succeeded.

## Reranker switch (off by default)

Reranking is disabled by default — the v2 daemon's cosine ranking is the
primary signal, and the reranker adds latency + a separate model for a modest
top-1 gain. To turn it back on you need a live reranker at
`GREPAI_RERANK_ENDPOINT`, then either:

- persistent: set `GREPAI_RERANK_ENABLED=1` in `~/.config/grepai/embedding.env`
- per call: `grepai-rerank "<query>" --rerank` (or `--no-rerank` to force off)

## Configuration

Environment variables, typically in `~/.config/grepai/embedding.env` (sourced
automatically by the launchers). Never write keys into repo files. Endpoints
point at any OpenAI-compatible gateway with an embedding model and a
`/v1/rerank` endpoint (default assumption `http://localhost:4000`).

```bash
# ~/.config/grepai/embedding.env
GREPAI_API_KEY=sk-...
GREPAI_RERANK_ENDPOINT=http://<gateway-host>:<port>/v1/rerank
GREPAI_RERANK_MODEL=bge-reranker-v2-m3
GREPAI_EMBED_ENDPOINT=http://<gateway-host>:<port>/v1   # used by grepai-setup
GREPAI_EMBED_MODEL=qwen3-embedding-4b
GREPAI_BIN=/path/to/grepai                              # optional: override search binary
```

Note: engine:v2 repos ignore per-repo embedder settings at search time — the
daemon's host config (`~/.local/state/grepai/daemon.json`) is authoritative.

See `reference/setup.md` for the full initialization recipe.
