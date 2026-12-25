# Local branch: what it carries relative to upstream

`local` = upstream release `v0.8.1` (base) + the `topic/*` branches below. Tags are
`v<base>-local<NN>`. Rules: eejd/macports-ports-local `docs/development-model.md`,
"Forks, upstreams and port tiers".

| Change | Branch | Origin | Upstream status |
|---|---|---|---|
| fix(scheduler): drain final update after shutdown_event is set (the last request's completion could be dropped from the report) | `topic/scheduler-drain-final-update` | own work (eejd/py-guidellm#1) | Not submitted by us. Same defect: vllm-project/guidellm#1221, fixed by vllm-project/guidellm#1223 (merged 2026-10-27, in v0.9.0). Drop this topic when `local` merges v0.9.0 or later. |
| feat(openai): backend options `api_key_file` (bearer token from an owner-only file) and `continuous_usage_stats` (default on; off omits, for chat completions, the `stream_options` key that `rec serve` rejects) | `topic/rec-openai-auth-usage` | own work (eejd/py-guidellm#2), first in `v0.8.1-local02` | Not submitted by us. v0.9.0 has its own `api_key_file` (vllm-project/guidellm#1458) without the ownership, mode, symlink and size checks, and no `continuous_usage_stats` option. When `local` merges v0.9.0 or later, take upstream's `api_key_file` and decide whether those checks and the option are still needed. |
