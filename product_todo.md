# Product TODO — User Journeys

Each journey is a thing you actually do in the app. Features are grouped under the journey they belong to, so it's easy to test end-to-end.

## Current build order

Updated 2026-06-04 — Session 2: consolidating on qBittorrent + mediacore + ledger + scan coordinator.

1. **Journey 1 · Queue a download** — consolidate on qBittorrent + shared plumbing + ledger (P1).

---

## Journey 1 · Queue a download

> I submit a URL and the video is downloaded and ready to watch.

| Status | Feature | Notes | Feedback | Complexity | NeedsInput |
|--------|---------|-------|----------|------------|------------|
| ✅ | Initial setup | Server running on Flask at 8888 | | | |
| ✅ | Consolidate on qBittorrent | Removed local qbt helpers; magnets + .torrents go via `asyncio.run(qbt.add_magnet/add_torrent)` | | M | |
| ✅ | Adopt shared mediacore | config.py trimmed to yt-dlp-only; _cfg from load_config(); StashClient at module scope | | M | |
| ✅ | Write to pipeline ledger | ledger.upsert on every ingest (magnet→queued, emp→queued, ytdlp→downloading); qbt_hash + hex btih captured for the reconciler | | M | |
| ✅ | Use debounced scan coordinator | on_downloads_complete calls scan_coordinator.request_scan(); /stash-reload also routed | | L | |

---

## Raja Intake Queue

*(empty — add new feature requests here)*
