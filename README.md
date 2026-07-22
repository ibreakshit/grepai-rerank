# grepai-rerank

A portable **AI-coding-agent skill** that adds a **reranking** stage on top of
[grepai](https://github.com/yoanbernabeu/grepai) semantic code search. Works as a
[Claude Code](https://docs.claude.com/claude-code) skill or an OpenAI Codex skill:
drop it into `~/.claude/skills/` or `~/.codex/skills/`.

grepai finds candidate code by embedding similarity; this wrapper can then
reorder those candidates with a cross-encoder reranker for sharper top-k
results. **Reranking is off by default** (`GREPAI_RERANK_ENABLED=0`): the
grepai v2 daemon already returns cosine-ranked results, so the reranker is
opt-in. Enable it with `GREPAI_RERANK_ENABLED=1` (needs a live `/v1/rerank`
endpoint) or per call with `--rerank`. When off, the wrapper returns grepai's
native order; when on but the reranker is unavailable, it falls back to native
order.

## Relationship to grepai

This project **does not modify grepai**. grepai ([yoanbernabeu/grepai](https://github.com/yoanbernabeu/grepai),
MIT) is used as-is via its `grepai`/`grepai-safe` binary. grepai has no reranking
stage of its own — the reranking here lives entirely in this wrapper, which:

1. runs `grepai search --json` to get candidates, then
2. **when reranking is enabled** (off by default), POSTs those candidates to an
   OpenAI-compatible `/v1/rerank` endpoint and re-sorts by relevance score;
   otherwise returns grepai's native order unchanged.

All credit for the underlying semantic search + indexing goes to grepai.

## How it works

```
query ──▶ grepai search --json ──▶ candidates ──▶ /v1/rerank ──▶ reordered top-k
              (embedding recall)                    (cross-encoder)
                                          └── on failure: grepai's native order ──┘
```

- **Embeddings / recall:** grepai's local vector index (`.grepai/`), embedded via
  any OpenAI-compatible embedding model.
- **Rerank:** any OpenAI-compatible `/v1/rerank` endpoint (e.g. `bge-reranker-v2-m3`
  behind a [LiteLLM](https://github.com/BerriAI/litellm) proxy in front of local
  llama.cpp / vLLM).

## Requirements

- [`grepai`](https://github.com/yoanbernabeu/grepai) on your `PATH` (v0.35+).
- An OpenAI-compatible gateway serving an embedding model (for grepai indexing).
  - A `/v1/rerank` endpoint is optional — needed only if you enable reranking
    (`GREPAI_RERANK_ENABLED=1`).
- Python 3 and Bash (standard library only — no pip installs).

## Install

```bash
git clone https://github.com/ibreakshit/grepai-rerank \
  ~/.claude/skills/grepai-code-search        # or ~/.codex/skills/
chmod +x ~/.claude/skills/grepai-code-search/scripts/*
```

## Configure

All config is via environment variables, conventionally kept in
`~/.config/grepai/embedding.env` (sourced automatically by the launchers). This
file is **not** part of the repo — keep your keys and internal endpoints there.

```bash
# ~/.config/grepai/embedding.env
GREPAI_API_KEY=sk-...
GREPAI_EMBED_ENDPOINT=http://<gateway-host>:<port>/v1        # for grepai-setup
GREPAI_EMBED_MODEL=qwen3-embedding-4b
GREPAI_RERANK_ENDPOINT=http://<gateway-host>:<port>/v1/rerank
GREPAI_RERANK_MODEL=bge-reranker-v2-m3
```

Code defaults assume `http://localhost:4000`; override via the vars above.

## Usage

Search the current repo:

```bash
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "where requests are retried"
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "auth token refresh path" --limit 8 --candidates 60 --json
```

Search across every indexed repo on the host (grepai v2 / daemon):

```bash
grepai search-all "where else is retry backoff implemented" --json
```

| Flag | Meaning | Default |
|---|---|---|
| `-l, --limit N` | final result count | 10 |
| `-c, --candidates N` | candidates retrieved before reranking | 50 |
| `--path PREFIX` | restrict to a path prefix | — |
| `--json` | machine-readable output | text |
| `--rerank` / `--no-rerank` | override the reranker switch for this call | env (off) |

The output's `source` field is `grepai` for grepai's native (cosine) order —
the default, reranker off — or `reranker` when reranking is enabled and
succeeded.

**Setup & index freshness:** initialize a repo once with `scripts/grepai-setup`
(writes `.grepai/config.yaml` with `engine: v2`). On **grepai v2** (the daemon
engine) freshness is then automatic — the grepaid host daemon watches every
registered repo, so no `grepai watch` is needed. On a **legacy v1** repo (one
whose config predates v2), each `grepai-rerank` call instead revives the
per-repo watcher automatically (`grepai-ensure-watch`, which no-ops on v2
repos).

## License

MIT — see [LICENSE](LICENSE). grepai is a separate MIT-licensed project by
[@yoanbernabeu](https://github.com/yoanbernabeu).
