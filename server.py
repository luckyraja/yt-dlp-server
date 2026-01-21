#!/usr/bin/env python3
"""YT-DLP Remote Download Server"""

import json
import subprocess
import logging
import requests
from logging.handlers import RotatingFileHandler
from flask import Flask, request, jsonify, render_template
from download_manager import DownloadManager
from config import (
    HOST, PORT, DOWNLOAD_PATH, YT_DLP_PATH,
    YT_DLP_OPTIONS, OUTPUT_TEMPLATE, LOG_FILE,
    STASH_GRAPHQL_URL, STASH_API_KEY,
    STASH_AUTO_SCAN, STASH_AUTO_SCAN_DELAY
)

app = Flask(__name__)

# Initialize download manager (callback will be set after app logger is configured)
manager = None

# Configure logging
handler = RotatingFileHandler(LOG_FILE, maxBytes=10000, backupCount=1)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
app.logger.addHandler(handler)
app.logger.setLevel(logging.INFO)


# Callback for auto-scan when all downloads complete
def on_downloads_complete():
    """Called when all downloads are finished."""
    app.logger.info('All downloads complete - triggering auto-scan')
    success, error = trigger_stash_scan()
    if not success:
        app.logger.error(f'Auto-scan failed: {error}')


# Initialize download manager with auto-scan callback
manager = DownloadManager(
    on_all_complete_callback=on_downloads_complete,
    auto_scan_enabled=STASH_AUTO_SCAN,
    auto_scan_delay=STASH_AUTO_SCAN_DELAY
)



@app.after_request
def add_cors_headers(response):
    """Add CORS headers to allow cross-origin requests from bookmarklet."""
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


def trigger_stash_scan():
    """Trigger a metadata scan on the Stash server."""
    try:
        mutation = """
        mutation {
            metadataScan(input: { paths: [] })
        }
        """

        response = requests.post(
            STASH_GRAPHQL_URL,
            headers={
                'Content-Type': 'application/json',
                'ApiKey': STASH_API_KEY
            },
            json={'query': mutation},
            timeout=10
        )

        response.raise_for_status()
        result = response.json()

        if result.get('errors'):
            error_msg = ' | '.join([e.get('message', 'Unknown error') for e in result['errors']])
            app.logger.error(f'Stash scan failed: {error_msg}')
            return False, error_msg

        app.logger.info('Stash metadata scan triggered successfully')
        return True, None

    except requests.RequestException as e:
        app.logger.error(f'Stash scan network error: {str(e)}')
        return False, f'Network error: {str(e)}'
    except Exception as e:
        app.logger.error(f'Stash scan unexpected error: {str(e)}')
        return False, str(e)


@app.route('/download', methods=['GET', 'POST'])
def download():
    """Handle download requests."""
    # Get URL from request
    if request.method == 'POST':
        url = request.form.get('url') or request.json.get('url') if request.is_json else None
    else:
        url = request.args.get('url')

    if not url:
        return jsonify({
            'status': 'error',
            'message': 'No URL provided'
        }), 400

    print(f'Received download request for: {url}')
    app.logger.info(f'Received download request for: {url}')

    # Validate URL and get video info
    info, error = validate_and_get_info(url)

    if error:
        app.logger.error(f'Validation failed for {url}: {error}')
        return jsonify({
            'status': 'error',
            'message': error
        }), 400

    title = info.get('title', 'Unknown')
    duration = info.get('duration')

    # Start background download with progress tracking
    download_id = manager.start_download(
        url, DOWNLOAD_PATH, YT_DLP_PATH, YT_DLP_OPTIONS, OUTPUT_TEMPLATE
    )

    app.logger.info(f'Download started: {title} (ID: {download_id})')

    response = {
        'status': 'started',
        'title': title,
        'id': download_id
    }

    if duration:
        response['duration'] = duration

    return jsonify(response)


@app.route('/')
def index():
    """Render the download progress UI."""
    return render_template('index.html')


@app.route('/status')
def status():
    """Get download status (all downloads or specific download by ID)."""
    download_id = request.args.get('id')
    return jsonify(manager.get_status(download_id))


@app.route('/stash-reload', methods=['POST'])
def stash_reload():
    """Trigger Stash metadata scan."""
    app.logger.info('Manual Stash scan requested')
    success, error = trigger_stash_scan()

    if success:
        return jsonify({'status': 'success', 'message': 'Stash scan started'})
    else:
        return jsonify({'status': 'error', 'message': error}), 500


@app.route('/health')
def health():
    """Health check endpoint."""
    return jsonify({
        'status': 'ok',
        'service': 'yt-dlp-server',
        'download_path': DOWNLOAD_PATH
    })


if __name__ == '__main__':
    app.logger.info(f'Starting YT-DLP Server on {HOST}:{PORT}')
    app.logger.info(f'Downloads will be saved to: {DOWNLOAD_PATH}')
    app.run(host=HOST, port=PORT, debug=False)
