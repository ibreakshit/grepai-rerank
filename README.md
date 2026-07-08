# grepai-rerank

A portable **AI-coding-agent skill** that adds a **reranking** stage on top of
[grepai](https://github.com/yoanbernabeu/grepai) semantic code search. Works as a
[Claude Code](https://docs.claude.com/claude-code) skill or an OpenAI Codex skill:
drop it into `~/.claude/skills/` or `~/.codex/skills/`.

grepai finds candidate code by embedding similarity; this wrapper then reorders
those candidates with a cross-encoder reranker for sharper top-k results, and
falls back to grepai's native order if the reranker is unavailable.

## Relationship to grepai

This project **does not modify grepai**. grepai ([yoanbernabeu/grepai](https://github.com/yoanbernabeu/grepai),
MIT) is used as-is via its `grepai`/`grepai-safe` binary. grepai has no reranking
stage of its own — the reranking here lives entirely in this wrapper, which:

1. runs `grepai search --json` to get candidates, then
2. POSTs those candidates to an OpenAI-compatible `/v1/rerank` endpoint and
   re-sorts by relevance score.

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
- An OpenAI-compatible gateway serving:
  - an embedding model (for grepai indexing), and
  - a `/v1/rerank` endpoint (for this wrapper).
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
GREPAI_EMBED_MODEL=qwen3-embedding-8b
GREPAI_RERANK_ENDPOINT=http://<gateway-host>:<port>/v1/rerank
GREPAI_RERANK_MODEL=bge-reranker-v2-m3
```

Code defaults assume `http://localhost:4000`; override via the vars above.

## Usage

Initialize a repo (once), build the index, then search:

```bash
cd your-repo
~/.claude/skills/grepai-code-search/scripts/grepai-setup   # writes .grepai/config.yaml
grepai watch --background                                   # build + maintain index

~/.claude/skills/grepai-code-search/scripts/grepai-rerank "where requests are retried"
~/.claude/skills/grepai-code-search/scripts/grepai-rerank "auth token refresh path" --limit 8 --candidates 60 --json
```

| Flag | Meaning | Default |
|---|---|---|
| `-l, --limit N` | final result count | 10 |
| `-c, --candidates N` | candidates retrieved before reranking | 50 |
| `--path PREFIX` | restrict to a path prefix | — |
| `--json` | machine-readable output | text |

The output's `source` field is `reranker` on success, or `grepai` when it fell
back to grepai's native ordering.

## License

MIT — see [LICENSE](LICENSE). grepai is a separate MIT-licensed project by
[@yoanbernabeu](https://github.com/yoanbernabeu).
