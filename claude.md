# YT-DLP Remote Downloader

A lightweight web server that enables one-click video downloads from iOS Safari to a Mac mini using yt-dlp.

## Project Goals

### Primary Objective
Create a minimal web service that accepts video URLs via HTTP requests and downloads them to a specified directory using yt-dlp, accessible from iOS Safari via bookmarklet.

### Key Requirements
- Single-tap video download from Safari on iOS
- Downloads execute on Mac mini (192.168.1.22) and save to `/Volumes/Rajdisk/cda`
- Background download execution (non-blocking responses)
- Automatic startup on Mac mini boot
- Simple error handling and status reporting
- Network-only access (no public internet exposure)

### Non-Goals
- Complex queue management or download history UI
- User authentication (running on trusted home network)
- Multi-user support
- Download progress tracking
- Video format conversion or post-processing

## Project Structure

```
yt-dlp-server/
├── CLAUDE.md                    # This file
├── server.py                    # Flask web server
├── requirements.txt             # Python dependencies
├── config.py                    # Configuration settings
├── com.user.ytdlp.plist        # LaunchAgent for auto-start
├── bookmarklet.js              # Safari bookmarklet code
├── README.md                    # User-facing documentation
├── venv/                        # Python virtual environment
└── logs/                        # Server logs directory
```

### File Descriptions

**server.py**
- Flask application with single `/download` endpoint
- Accepts GET/POST requests with `url` parameter
- Spawns yt-dlp subprocess in background
- Returns JSON response confirming download start or error
- Logs requests and errors for debugging

**config.py**
- Centralized configuration (download path, port, yt-dlp location)
- Easy modification without touching server code

**requirements.txt**
- Flask (web framework)
- Any additional dependencies

**com.user.ytdlp.plist**
- macOS LaunchAgent configuration
- Ensures server runs on boot and restarts on crash

**bookmarklet.js**
- JavaScript code for Safari bookmarklet
- Fetches current URL and sends to server
- Shows alert with download status

## Technical Decisions

### Why Flask?
- Minimal dependencies
- Standard Python library, already on macOS
- Perfect for single-endpoint services
- Easy to debug and extend

### Why Background Execution?
- Large video downloads can take minutes
- HTTP requests from bookmarklets timeout quickly
- Fire-and-forget UX is simpler than polling for status

### Why Port 8888?
- Non-privileged port (no sudo needed)
- Port 8080 was taken by OrbStack, 5000 by AirPlay Receiver
- Easy to remember

## Deployment Plans

### Phase 1: Initial Setup
1. Create project directory: `~/projects/yt-dlp-server`
2. Implement `server.py` with basic `/download` endpoint
3. Create `requirements.txt` and `config.py`
4. Test manually: `python3 server.py`
5. Verify downloads work with curl: `curl "http://192.168.1.22:8888/download?url=TEST_URL"`

### Phase 2: LaunchAgent Configuration
1. Create `com.user.ytdlp.plist` with correct paths
2. Copy to `~/Library/LaunchAgents/`
3. Load with: `launchctl load ~/Library/LaunchAgents/com.user.ytdlp.plist`
4. Verify it's running: `launchctl list | grep ytdlp`
5. Test restart behavior: `launchctl unload` then `load`

### Phase 3: iOS Bookmarklet Setup
1. Minify `bookmarklet.js` into single line with `javascript:` prefix
2. Create dummy bookmark in Safari on iOS
3. Edit bookmark to replace URL with bookmarklet code
4. Move to Favorites for easy access
5. Test on actual video URLs (YouTube, etc.)

### Phase 4: Production Hardening
1. Add basic logging to file for debugging
2. Test edge cases (invalid URLs, network errors, disk full)
3. Add optional basic auth if needed (low priority)
4. Document known limitations (site-specific issues with yt-dlp)

### Phase 5: Optional Enhancements (Future)
- `/status` endpoint showing recent downloads
- Simple web UI for manual URL entry
- Webhook/notification when download completes
- Support for download options (quality, format)

## Configuration Details

### Server Configuration
```python
HOST = '0.0.0.0'  # Listen on all interfaces
PORT = 8888
DOWNLOAD_PATH = '/Volumes/Rajdisk/cda'
YT_DLP_PATH = '/opt/homebrew/bin/yt-dlp'
LOG_FILE = '~/yt-dlp-server.log'  # Optional
```

### YT-DLP Options
Default template: `%(title)s.%(ext)s`

Consider adding:
- `--no-playlist` to download single videos only
- `--format best` or specific format codes
- `--write-thumbnail` if thumbnails wanted
- `--embed-subs` for subtitles

### Network Security
- Server binds to all interfaces but only accessible on LAN
- No authentication by default (trusted network)
- Consider adding IP whitelist if desired
- Could add HTTPS with self-signed cert (overkill for home use)

## Testing Strategy

### Manual Tests
1. Valid YouTube URL → verify download starts
2. Invalid URL → verify error handling
3. Already-downloaded video → verify yt-dlp handles gracefully
4. Network disconnected → verify timeout behavior
5. Disk full → verify error propagation

### Integration Tests
1. Bookmarklet on various video sites (YouTube, Vimeo, etc.)
2. Multiple rapid-fire requests → verify no crashes
3. Server restart → verify LaunchAgent brings it back
4. Mac mini reboot → verify auto-start

### Edge Cases
- Very long URLs (URL encoding)
- Special characters in video titles
- Videos requiring authentication
- Age-restricted content
- Geo-blocked videos

## Monitoring & Maintenance

### Health Checks
- Periodically verify server responds: `curl http://192.168.1.22:8888/`
- Check LaunchAgent status: `launchctl list | grep ytdlp`
- Monitor disk space on `/Volumes/Rajdisk/cda`

### Logs
- Server logs should capture all requests and errors
- Consider log rotation if it grows large
- yt-dlp output captured separately for debugging

### Updates
- Keep yt-dlp updated: `brew upgrade yt-dlp`
- Flask updates via: `pip3 install --upgrade flask`
- Test after updates to ensure compatibility

## Known Limitations

1. **No progress feedback** - Fire and forget, won't know if download fails
2. **No queue management** - Multiple simultaneous downloads compete for bandwidth
3. **Limited error visibility** - Bookmarklet alert is basic
4. **Site-specific issues** - Some sites block yt-dlp or require cookies
5. **No duplicate detection** - Will re-download if run twice

## Success Metrics

- ✅ One-tap download from Safari on iOS
- ✅ Downloads complete successfully to correct directory
- ✅ Server auto-starts on Mac mini boot
- ✅ No manual SSH or terminal access needed for normal use
- ✅ Average response time under 500ms (just to start download)

## Future Considerations

If this gets heavy use, consider:
- Migrating to FastAPI for better async performance
- Adding a SQLite database for download history
- Creating a proper iOS share extension
- Adding Tailscale for remote access outside home network
- Containerizing with Docker for easier deployment
