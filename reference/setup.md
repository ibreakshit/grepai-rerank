# grepai setup & index management

## Initialize a repository

From the repo root:

```bash
~/.claude/skills/grepai-code-search/scripts/grepai-setup
```

This runs `grepai init -p openai -m qwen3-embedding-8b -b gob --yes` and patches
`embedder.endpoint` in `.grepai/config.yaml` to the local endpoint. It is
idempotent — if `.grepai/config.yaml` already exists it does nothing; pass
`--force` to reinitialize from scratch.

The resulting `embedder` block (the only part the helper changes) looks like:

```yaml
embedder:
    provider: openai
    model: qwen3-embedding-8b
    endpoint: http://localhost:4000/v1   # set via GREPAI_EMBED_ENDPOINT
    parallelism: 4
```

The endpoint written into the config comes from `GREPAI_EMBED_ENDPOINT`
(default `http://localhost:4000/v1`), so point it at your gateway before running
`grepai-setup`.

The API key is **not** stored in the config — it comes from the environment
(`~/.config/grepai/embedding.env`, sourced by `grepai-rerank`; for standalone
`grepai`/`grepai watch` commands, ensure `OPENAI_API_KEY` or `GREPAI_API_KEY` is
exported). `dimensions` is intentionally omitted — 4096 is native to the model.

## Build and maintain the index

grepai ships its own background daemon; there is nothing to wrap.

```bash
grepai watch --background        # initial scan + index, then watches for changes
grepai watch --status            # is the watcher running? indexing progress
grepai watch --stop              # stop the watcher
grepai status                    # files indexed, chunk count, index size, provider
```

The watcher skips unchanged files by mtime, debounces rapid edits (500 ms), and
does atomic updates. Logs land in `~/.local/state/grepai/logs/` (not rotated —
truncate or logrotate periodically).

## Overriding endpoints

`grepai-setup` honors these environment variables:

```bash
GREPAI_EMBED_ENDPOINT=http://host:port/v1     # embedder endpoint written to config
GREPAI_EMBED_MODEL=qwen3-embedding-8b         # embedding model
GREPAI_BIN=/path/to/grepai-safe               # which binary to init with
```

## Notes

- Embedding + rerank can be served from any reachable OpenAI-compatible gateway
  (local or on your LAN); set the endpoints via the env vars above.
- The search pipeline prefers the `grepai-safe` binary when present, falling back
  to `grepai`.
- grepai can also run as its own MCP server (`grepai mcp-serve`), but that path
  has no reranking — this skill deliberately uses the rerank wrapper instead.
