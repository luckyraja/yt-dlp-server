# YT-DLP Remote Downloader

> **⚠️ RETIRED (2026-06-10).** This server was absorbed into
> [StashTock](../StashTock) — see `POST /api/ingest` and the admin pane's
> Downloads view there. It had been dead since ~June 5: OrbStack now owns
> port 8888 and the LaunchAgent was never reinstalled. Kept for reference only.

One-tap video downloads from iOS Safari to your Mac.

## Quick Start

### 1. Start the Server

```bash
cd ~/projects/yt-dlp-server
./venv/bin/python server.py
```

Server runs at `http://192.168.1.22:8888`

### 2. Test with curl

```bash
curl "http://localhost:8888/download?url=https://www.youtube.com/watch?v=jNQXAC9IVRw"
```

### 3. Set Up iOS Bookmarklet

1. Create any bookmark in Safari on iOS
2. Edit the bookmark and replace the URL with:

```
javascript:(function(){const s='http://192.168.1.22:8888';fetch(`${s}/download?url=${encodeURIComponent(location.href)}`).then(r=>r.json()).then(d=>{alert(d.status==='started'?`Download started:\n${d.title}`:`Error: ${d.message}`)}).catch(e=>alert(`Failed: ${e.message}`))})();
```

3. Name it "Download Video" and save to Favorites

### 4. Auto-Start on Boot

```bash
# Copy LaunchAgent
cp com.user.ytdlp.plist ~/Library/LaunchAgents/

# Load it
launchctl load ~/Library/LaunchAgents/com.user.ytdlp.plist

# Verify it's running
launchctl list | grep ytdlp
```

## Configuration

Edit `config.py` to change:
- `PORT` - Server port (default: 8888)
- `DOWNLOAD_PATH` - Where videos are saved
- `YT_DLP_OPTIONS` - yt-dlp download options

## Usage

1. Navigate to any video page in Safari on iOS
2. Tap the bookmarklet
3. Wait 2-3 seconds for validation
4. See alert with video title confirmation
5. Video downloads to `/Volumes/Rajdisk/cda`

## Logs

Logs are in `~/projects/yt-dlp-server/logs/`:
- `stdout.log` - Server output
- `stderr.log` - Errors

## Troubleshooting

**Server not responding?**
```bash
launchctl list | grep ytdlp
# Restart if needed:
launchctl unload ~/Library/LaunchAgents/com.user.ytdlp.plist
launchctl load ~/Library/LaunchAgents/com.user.ytdlp.plist
```

**Check recent logs:**
```bash
tail -20 ~/projects/yt-dlp-server/logs/stderr.log
```
