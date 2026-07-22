# grepai setup & index management

## Initialize a repository

From the repo root:

```bash
~/.claude/skills/grepai-code-search/scripts/grepai-setup
```

This runs `grepai init -p openai -m qwen3-embedding-4b -b gob --engine v2 --yes`
and patches
`embedder.endpoint` in `.grepai/config.yaml` to the local endpoint. It is
idempotent — if `.grepai/config.yaml` already exists it does nothing; pass
`--force` to reinitialize from scratch.

The resulting `embedder` block (the only part the helper changes) looks like:

```yaml
embedder:
    provider: openai
    model: qwen3-embedding-4b
    endpoint: http://localhost:4000/v1   # set via GREPAI_EMBED_ENDPOINT
    parallelism: 1                        # slow endpoints: no concurrency benefit
    batch_size: 20                        # chunks per request (keeps under the client timeout)
```

The endpoint written into the config comes from `GREPAI_EMBED_ENDPOINT`
(default `http://localhost:4000/v1`), so point it at your gateway before running
`grepai-setup`.

The API key is **not** stored in the config — it comes from the environment
(`~/.config/grepai/embedding.env`, sourced by `grepai-rerank`; for standalone
`grepai`/`grepai watch` commands, ensure `OPENAI_API_KEY` or `GREPAI_API_KEY` is
exported). `dimensions` is intentionally omitted — 2560 is native to
qwen3-embedding-4b.

## Build and maintain the index

> **grepai v2 (daemon):** this whole section is v1-only. On a repo with
> `engine: v2` in `.grepai/config.yaml`, the grepaid host daemon watches and
> reindexes automatically — there is no per-repo watcher, `grepai watch` is
> intercepted, and `grepai-ensure-watch` no-ops. Just search.

Indexing is **automatic** (legacy v1): each `grepai-rerank` search runs
`grepai-ensure-watch`, which starts the watcher if it is down, revives a
stale/zombie watcher, and restarts a hung one. So after `grepai-setup` you can
just search — the first search brings the watcher up and it stays up, keeping
the index fresh.

The watcher skips unchanged files by mtime, debounces rapid edits (500 ms), and
does atomic updates. Logs land in `~/.local/state/grepai/logs/` (not rotated —
truncate or logrotate periodically).

### Manual control (if you want it)

grepai's own daemon controls still work directly:

```bash
grepai watch --background        # start watcher (initial scan + live updates)
grepai watch --status            # is the watcher running?
grepai watch --stop              # stop the watcher
grepai status                    # files indexed, chunk count, index size, provider
```

### Self-heal behavior

`grepai-ensure-watch` (run automatically after each search, for next time):

- **down / zombie pidfile** → starts a fresh watcher.
- **hung** (index older than the newest edit by more than `GREPAI_WATCH_STALE_SECS`,
  default 60s, while the process claims to be running) → stop/kill + restart.
- **gateway unreachable** → prints a `GREPAI-ALERT:` line and *skips* reviving
  (a fresh watcher couldn't embed anyway). Search still runs on the existing index.

It always exits 0 — a failed heal never blocks discovery. Disable with
`GREPAI_NO_AUTO_WATCH=1`.

## Overriding endpoints

`grepai-setup` honors these environment variables:

```bash
GREPAI_EMBED_ENDPOINT=http://host:port/v1     # embedder endpoint written to config
GREPAI_EMBED_MODEL=qwen3-embedding-4b         # embedding model
GREPAI_BIN=/path/to/grepai-safe               # which binary to init with
```

## Notes

- Embedding + rerank can be served from any reachable OpenAI-compatible gateway
  (local or on your LAN); set the endpoints via the env vars above.
- The search pipeline prefers the `grepai-safe` binary when present, falling back
  to `grepai`.
- grepai can also run as its own MCP server (`grepai mcp-serve`), but that path
  has no reranking — this skill deliberately uses the rerank wrapper instead.
