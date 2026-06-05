# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Flask-based web server for remote video downloads using yt-dlp and torrent downloads via Transmission. Designed for one-click downloads from iOS Safari to a Mac mini, with real-time progress tracking and optional Stash media server integration.

## Core Architecture

### Three-Layer Design

1. **Flask Web Server** (`server.py`)
   - HTTP endpoints for download requests, status queries, and Stash integration
   - URL validation using yt-dlp's `--dump-json` before accepting downloads
   - CORS-enabled for cross-origin bookmarklet requests

2. **Download Manager** (`download_manager.py`)
   - Thread-based download orchestration with real-time progress parsing
   - Parses yt-dlp stdout using regex to extract progress, speed, ETA, and filenames
   - Auto-scan trigger: when all downloads complete, optionally triggers Stash metadata scan after configurable delay

3. **Configuration** (`config.py`)
   - Centralized settings for paths, server, yt-dlp options, and Stash integration
   - **IMPORTANT**: Contains sensitive data (API keys) - never commit changes to this file

### Key Endpoints

- `GET/POST /download?url=<video_url|magnet_link|torrent_file_url>` - Unified endpoint that detects URL type:
  - Video URLs: Validates with yt-dlp, starts background download, returns JSON with title and download ID
  - Magnet links: Adds torrent to Transmission via RPC, returns success confirmation
  - .torrent file URLs: Downloads .torrent file and adds to Transmission (for sites like empornium.sx)
- `GET /status?id=<download_id>` - Returns progress for specific download or all downloads if no ID provided
- `POST /stash-reload` - Manually triggers Stash metadata scan
- `GET /health` - Health check endpoint
- `GET /` - Serves web UI for monitoring download progress

### Threading Model

Each download runs in a daemon thread spawned by `DownloadManager`. Progress is parsed line-by-line from yt-dlp's `--newline` output and stored in a thread-safe dictionary protected by a lock.

When all downloads finish, a delayed timer triggers the Stash scan callback to ensure files are written before scanning.

### Bookmarklet Usage

The enhanced bookmarklet (in `bookmarklet.js`) intelligently detects what to download:

1. **Priority order:**
   - Current URL if it's a magnet link → sends magnet to Transmission
   - Current URL if it's a .torrent download URL → downloads .torrent and adds to Transmission
   - First `.torrent` download link on page (e.g., empornium.sx) → downloads and adds to Transmission
   - First magnet link on page → sends to Transmission
   - Falls back to current page URL → validates with yt-dlp for video download

2. **User feedback:**
   - Shows confirmation dialog before sending
   - Displays detected link type (torrent/magnet/page)
   - Shows truncated URL for review
   - User can cancel if wrong link detected

3. **Supported sites:**
   - Empornium.sx (detects `torrents.php?action=download` links)
   - Any site with direct `.torrent` file downloads
   - Any site with magnet links
   - YouTube and other yt-dlp compatible video sites

## Common Development Commands

### Running the Server

```bash
# Development mode (from project root)
./venv/bin/python server.py

# Production mode (via LaunchAgent)
launchctl load ~/Library/LaunchAgents/com.user.ytdlp.plist
launchctl list | grep ytdlp
```

### Testing

```bash
# Test video download endpoint
curl "http://localhost:8888/download?url=https://www.youtube.com/watch?v=jNQXAC9IVRw"

# Test magnet link endpoint
curl "http://localhost:8888/download?url=magnet:?xt=urn:btih:..."

# Test .torrent file endpoint (empornium.sx or direct .torrent URL)
curl "http://localhost:8888/download?url=https://www.empornium.sx/torrents.php?action=download&id=..."

# Check status
curl "http://localhost:8888/status"

# Health check
curl "http://localhost:8888/health"

# Trigger Stash scan
curl -X POST "http://localhost:8888/stash-reload"
```

### Logs

```bash
# LaunchAgent logs
tail -f ~/projects/yt-dlp-server/logs/stdout.log
tail -f ~/projects/yt-dlp-server/logs/stderr.log

# Application log
tail -f ~/yt-dlp-server.log
```

### Dependency Management

```bash
# Install dependencies
./venv/bin/pip install -r requirements.txt

# Add new dependency
./venv/bin/pip install <package>
# Then update requirements.txt:
./venv/bin/pip freeze | grep -i <package> >> requirements.txt
```

### LaunchAgent Management

```bash
# Reload after editing plist or code
launchctl unload ~/Library/LaunchAgents/com.user.ytdlp.plist
launchctl load ~/Library/LaunchAgents/com.user.ytdlp.plist

# Stop the service
launchctl unload ~/Library/LaunchAgents/com.user.ytdlp.plist

# Check if running
launchctl list | grep ytdlp
```

## Technical Details

### Download Flow

**Video Downloads:**
1. Bookmarklet/client sends URL to `/download` endpoint
2. Server detects it's not a magnet link or .torrent file URL
3. Server validates URL with `yt-dlp --dump-json --no-download` (30s timeout)
4. If valid, `DownloadManager.start_download()` spawns thread and returns UUID
5. Thread runs yt-dlp with `--newline` flag for parseable output
6. Progress parser extracts data via regex and updates shared state
7. On completion, checks if all downloads done → schedules Stash scan timer
8. Timer fires after delay → triggers GraphQL mutation to Stash server

**Torrent Downloads (Magnet Links):**
1. Bookmarklet/client sends magnet link to `/download` endpoint
2. Server detects URL starts with `magnet:`
3. Sends RPC request to Transmission at `localhost:9091` with:
   - Method: `torrent-add`
   - Filename: magnet URL
   - Download directory: `/Volumes/Rajdisk/cda`
4. Handles CSRF token (X-Transmission-Session-Id header)
5. Returns torrent name and success status

**Torrent Downloads (.torrent Files):**
1. Bookmarklet/client sends .torrent file URL to `/download` endpoint (e.g., empornium.sx download link)
2. Server detects URL contains `torrents.php?action=download` or ends with `.torrent`
3. Server downloads the .torrent file via HTTP GET (preserving authentication params in URL)
4. Base64-encodes the .torrent file content
5. Sends RPC request to Transmission with:
   - Method: `torrent-add`
   - Metainfo: base64-encoded .torrent file
   - Download directory: `/Volumes/Rajdisk/cda`
6. Handles CSRF token (X-Transmission-Session-Id header)
7. Returns torrent name and success status

### Stash Integration

Auto-scan feature triggers when:
- `STASH_AUTO_SCAN = True` in config
- All active downloads complete
- At least one download finished successfully

The scan is delayed by `STASH_AUTO_SCAN_DELAY` seconds to ensure filesystem writes complete.

GraphQL mutation used:
```graphql
mutation {
    metadataScan(input: { paths: [] })
}
```

### Transmission Integration

Torrent downloads use Transmission's RPC API:
- RPC endpoint: `http://localhost:9091/transmission/rpc`
- No authentication required (localhost whitelisted)
- CSRF protection: First request returns 409 with session ID, second request includes it
- Downloads go to: `/Volumes/Rajdisk/cda` (same as video downloads)
- RPC method: `torrent-add` with `filename` (magnet URL) and `download-dir` parameters

### Progress Parsing Patterns

The download manager uses these regex patterns:
- Progress: `r'(\d+\.?\d*)%'`
- Speed: `r'at\s+([\d.]+\w+/s)'`
- ETA: `r'ETA\s+([\d:]+)'`
- Filename: `r'Destination:\s+(.+)$'`
- Already downloaded: `r'has already been downloaded'`

### Configuration Override Pattern

When modifying behavior, prefer changing `config.py` over hardcoding in `server.py`. This keeps deployment-specific settings separate from application logic.

## Important Constraints

### Security
- No authentication - designed for trusted home network only
- Stash API key is stored in plaintext in `config.py`
- Server binds to `0.0.0.0` (all interfaces) but assumes LAN-only access

### Error Handling
- URL validation has 30-second timeout to prevent hanging
- Invalid URLs return 400 with error message from yt-dlp stderr
- Download errors are captured but not surfaced to bookmarklet (fire-and-forget)

### Concurrent Downloads
- Multiple simultaneous downloads are supported
- No bandwidth limiting or queue prioritization
- Each download gets its own thread

## Network Environment

- Production server: Mac mini at `192.168.1.22:8888`
- Stash server: `100.115.160.89:9999/graphql`
- Transmission RPC: `localhost:9091/transmission/rpc`
- Download destination: `/Volumes/Rajdisk/cda` (both videos and torrents)
- Network: Tailscale VPN for internal access

## Known Issues & Limitations

1. No retry logic for failed downloads
2. No duplicate detection - same URL will download twice
3. Stash API key stored in source code (acceptable for home network)
4. Progress parsing relies on yt-dlp output format remaining stable
5. Torrent progress not tracked in web UI (only video downloads show progress)
6. Transmission must be running for torrent additions to work
7. .torrent file downloads assume no authentication beyond URL parameters (cookies not supported)

## VibeBan — Product Roadmap Workflow

`product_todo.md` at the repo root is the single source of truth for all features.
VibeBan (running at http://localhost:3333) reads this file and renders a live kanban board.

### Read it first

**At the start of every session, read `product_todo.md`.** It tells you what is done,
what is already in progress, and what to work on next.

### Status emojis

| Emoji | Meaning | Board column |
|-------|---------|--------------|
| `🔲` | Todo — not started | Todo |
| `🟡` | In progress — being worked on | In Progress |
| `🐛` | Bug — broken, needs a fix | Bug |
| `🧪` | Testing — finished, Raja is verifying | Testing |
| `✅` | Done — agent finished, Raja to review | Testing (review queue) |
| `📦` | Archived — Raja confirmed & closed | Hidden from board |

### Table row format

```
| emoji | Feature | Notes | Feedback | Complexity | NeedsInput |
```

- **Columns 4–6 are optional** — minimum valid row is `| emoji | Feature | Notes |`
- **Complexity**: `H` (days+), `M` (hours), `L` (minutes) — fill this in when you start a feature
- **NeedsInput**: put `!` here when you need Raja's decision before continuing

### Agent workflow — what to do

**Starting a feature:**
1. Change `🔲` → `🟡` on the row you're about to work on
2. Fill in the Complexity column (`H` / `M` / `L`) if it's empty
3. Update the `Updated YYYY-MM-DD` line in `## Current build order`

**Finishing a feature:**
1. Change `🟡` → `✅` — this moves the card into the Testing review queue for Raja
2. Add a brief note in the Notes column about what was done (1 line max)

**Blocked / need Raja's input:**
1. Keep `🟡`, set the NeedsInput column to `!`
2. Put your question or the decision needed in the Feedback column
3. This shows a 🚩 flag on the board so Raja sees it immediately

**Found a bug while working:**
1. Add a new row with `🐛` in the correct journey section
2. Notes column: one-line repro or description

### Format rules (parser-critical — do not break these)

- Journey headers: `## Journey N · Title` — exactly this format
- Never delete rows — only change the emoji (archived rows stay in the file as `📦`)
- No other emojis in the status cell — only the six above
- Keep the `Updated YYYY-MM-DD` line current after any change
