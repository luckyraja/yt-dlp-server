#!/usr/bin/env python3
"""YT-DLP Remote Download Server"""

import asyncio
import json
import re
import subprocess
import logging
import urllib.parse
from logging.handlers import RotatingFileHandler

import requests
from flask import Flask, request, jsonify, render_template

from mediacore import load_config, StashClient, ScanCoordinator, ledger
from mediacore import qbt

from download_manager import DownloadManager
from config import HOST, PORT, YT_DLP_PATH, YT_DLP_OPTIONS, OUTPUT_TEMPLATE, LOG_FILE

# ---------------------------------------------------------------------------
# Shared spine — one StashClient + one ScanCoordinator for the whole process.
# Mirror torrentfeeder/main.py create_app() scope.
# ---------------------------------------------------------------------------
_cfg = load_config()
_stash = StashClient(_cfg.stash.url, _cfg.stash.api_key)
scan_coordinator = ScanCoordinator(scan_fn=_stash.metadata_scan, window_seconds=60)
ledger.init_db(_cfg.paths.ledger_db)

app = Flask(__name__)

handler = RotatingFileHandler(LOG_FILE, maxBytes=10000, backupCount=1)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
app.logger.addHandler(handler)
app.logger.setLevel(logging.INFO)


def _on_downloads_complete():
    """Called by DownloadManager when all yt-dlp downloads finish."""
    app.logger.info('All downloads complete — requesting Stash scan')
    scan_coordinator.request_scan()


manager = DownloadManager(on_complete_callback=_on_downloads_complete)


@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    return response


def validate_and_get_info(url):
    """Validate URL and extract video info using yt-dlp."""
    try:
        result = subprocess.run(
            [YT_DLP_PATH, '--dump-json', '--no-download', '--no-playlist', url],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode != 0:
            error_msg = result.stderr.strip() or 'Unknown error'
            app.logger.error(f'yt-dlp validation failed: {error_msg}')
            return None, error_msg
        info = json.loads(result.stdout)
        return info, None
    except subprocess.TimeoutExpired:
        return None, 'Timeout: URL took too long to validate'
    except json.JSONDecodeError:
        return None, 'Failed to parse video information'
    except Exception as e:
        return None, str(e)


def _btih_from_magnet(magnet: str) -> str:
    """Extract and normalise the BTIH hex hash from a magnet link.

    qBittorrent stores hashes as lowercase hex.  Magnet xt= values are either:
    - 40-char hex  (e.g. urn:btih:a1b2c3...40chars)
    - 32-char Base32 (e.g. urn:btih:ABCDEFGHIJ...32chars uppercase)
    Both are normalised to lowercase hex so ledger qbt_hash matches qbt reports.
    Falls back to the raw magnet string only if no xt= param is present.
    """
    import base64 as _b64

    m = re.search(r'urn:btih:([A-Za-z0-9]+)', magnet, re.IGNORECASE)
    if not m:
        return magnet
    raw = m.group(1)
    if len(raw) == 40:
        # Already hex
        return raw.lower()
    if len(raw) == 32:
        # Base32 — pad to multiple of 8 and decode to 20 bytes → hex
        padded = raw.upper() + '=' * ((8 - len(raw) % 8) % 8)
        try:
            return _b64.b32decode(padded).hex()
        except Exception:
            pass
    # Unknown format — return lowercased as-is
    return raw.lower()


def _emp_id_from_url(url: str) -> str:
    """Extract the numeric id param from an empornium download URL."""
    params = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    ids = params.get('id', [])
    return ids[0] if ids else url


@app.route('/download', methods=['GET', 'POST', 'OPTIONS'])
def download():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
        return response

    # --- Parse URL from request ---
    if request.method == 'POST':
        # Bookmarklet can POST a .torrent file it downloaded in the browser
        if request.is_json and 'torrent_content' in request.json:
            import base64
            torrent_b64 = request.json.get('torrent_content')
            filename = request.json.get('filename', 'torrent.torrent')
            source_url = request.json.get('source_url', filename)
            torrent_bytes = base64.b64decode(torrent_b64)
            app.logger.info(f'Received .torrent file upload: {filename}')
            try:
                asyncio.run(qbt.add_torrent(
                    _cfg.qbt.url,
                    _cfg.qbt.username,
                    _cfg.qbt.password,
                    torrent_bytes,
                    _cfg.qbt.category,
                    _cfg.qbt.tags,
                    _cfg.qbt.save_path,
                ))
            except qbt.QbtError as exc:
                app.logger.error(f'qBittorrent error: {exc}')
                return jsonify({'status': 'error', 'message': str(exc)}), 500
            source_id = _emp_id_from_url(source_url) if 'empornium' in source_url else source_url
            _qbt_hash = asyncio.run(qbt.get_hash_for_newest(
                _cfg.qbt.url, _cfg.qbt.username, _cfg.qbt.password, _cfg.qbt.category
            ))
            ledger.upsert(_cfg.paths.ledger_db, source="emp", source_id=source_id, state="queued",
                          qbt_hash=_qbt_hash, save_path=_cfg.qbt.save_path)
            scan_coordinator.request_scan()
            app.logger.info(f'Torrent file added to qBittorrent: {filename} (qbt_hash={_qbt_hash})')
            return jsonify({'status': 'started', 'title': filename, 'type': 'torrent',
                            'message': f'Torrent added: {filename}'})

        url = request.form.get('url') or (request.json.get('url') if request.is_json else None)
    else:
        url = request.args.get('url')

    if not url:
        return jsonify({'status': 'error', 'message': 'No URL provided'}), 400

    app.logger.info(f'Received download request for: {url}')

    # --- Magnet link ---
    if url.startswith('magnet:'):
        app.logger.info('Detected magnet link — routing to qBittorrent')
        try:
            asyncio.run(qbt.add_magnet(
                _cfg.qbt.url,
                _cfg.qbt.username,
                _cfg.qbt.password,
                url,
                _cfg.qbt.category,
                _cfg.qbt.tags,
                _cfg.qbt.save_path,
            ))
        except qbt.QbtError as exc:
            app.logger.error(f'qBittorrent error: {exc}')
            return jsonify({'status': 'error', 'message': str(exc)}), 500
        btih = _btih_from_magnet(url)
        ledger.upsert(_cfg.paths.ledger_db, source="magnet", source_id=btih, state="queued",
                      qbt_hash=btih, save_path=_cfg.qbt.save_path)
        scan_coordinator.request_scan()
        app.logger.info(f'Magnet added to qBittorrent: {btih}')
        return jsonify({'status': 'started', 'title': 'Magnet Link', 'type': 'torrent',
                        'message': 'Magnet added to qBittorrent'})

    # --- .torrent file URL (empornium or direct .torrent link) ---
    if 'torrents.php?action=download' in url or url.endswith('.torrent'):
        app.logger.info(f'Detected .torrent URL — downloading and sending to qBittorrent')
        try:
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
        except requests.RequestException as exc:
            app.logger.error(f'Failed to download .torrent file: {exc}')
            return jsonify({'status': 'error', 'message': f'Download error: {exc}'}), 500
        torrent_bytes = resp.content
        app.logger.info(f'Downloaded .torrent file ({len(torrent_bytes)} bytes)')
        try:
            asyncio.run(qbt.add_torrent(
                _cfg.qbt.url,
                _cfg.qbt.username,
                _cfg.qbt.password,
                torrent_bytes,
                _cfg.qbt.category,
                _cfg.qbt.tags,
                _cfg.qbt.save_path,
            ))
        except qbt.QbtError as exc:
            app.logger.error(f'qBittorrent error: {exc}')
            return jsonify({'status': 'error', 'message': str(exc)}), 500
        source_id = _emp_id_from_url(url) if 'empornium' in url else url
        _qbt_hash = asyncio.run(qbt.get_hash_for_newest(
            _cfg.qbt.url, _cfg.qbt.username, _cfg.qbt.password, _cfg.qbt.category
        ))
        ledger.upsert(_cfg.paths.ledger_db, source="emp", source_id=source_id, state="queued",
                      qbt_hash=_qbt_hash, save_path=_cfg.qbt.save_path)
        scan_coordinator.request_scan()
        app.logger.info(f'Torrent file added to qBittorrent (source_id={source_id}, qbt_hash={_qbt_hash})')
        return jsonify({'status': 'started', 'title': 'Torrent File', 'type': 'torrent',
                        'message': 'Torrent file added to qBittorrent'})

    # --- Video download via yt-dlp ---
    info, error = validate_and_get_info(url)
    if error:
        app.logger.error(f'Validation failed for {url}: {error}')
        return jsonify({'status': 'error', 'message': error}), 400

    title = info.get('title', 'Unknown')
    duration = info.get('duration')

    ledger.upsert(_cfg.paths.ledger_db, source="ytdlp", source_id=url, title=title,
                  state="downloading")

    download_id = manager.start_download(
        url, _cfg.paths.download_dir, YT_DLP_PATH, YT_DLP_OPTIONS, OUTPUT_TEMPLATE
    )
    app.logger.info(f'Download started: {title} (ID: {download_id})')

    response = {'status': 'started', 'title': title, 'type': 'video', 'id': download_id}
    if duration:
        response['duration'] = duration
    return jsonify(response)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/status')
def status():
    download_id = request.args.get('id')
    return jsonify(manager.get_status(download_id))


@app.route('/stash-reload', methods=['POST'])
def stash_reload():
    """Trigger Stash metadata scan via the debounced coordinator."""
    app.logger.info('Manual Stash scan requested')
    scan_coordinator.request_scan()
    return jsonify({'status': 'success', 'message': 'Stash scan scheduled'})


@app.route('/health')
def health():
    return jsonify({
        'status': 'ok',
        'service': 'yt-dlp-server',
        'download_path': _cfg.paths.download_dir,
    })


if __name__ == '__main__':
    app.logger.info(f'Starting YT-DLP Server on {HOST}:{PORT}')
    app.logger.info(f'Downloads will be saved to: {_cfg.paths.download_dir}')
    app.run(host=HOST, port=PORT, debug=False)
