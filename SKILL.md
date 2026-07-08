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
   setup helper, then build the index:

   ```bash
   ~/.claude/skills/grepai-code-search/scripts/grepai-setup
   grepai watch --background        # initial index + live updates
   grepai watch --status            # check indexing progress
   ```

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

See `reference/setup.md` for the full initialization recipe and index management.
