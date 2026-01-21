#!/usr/bin/env python3
"""YT-DLP Remote Download Server"""

import json
import subprocess
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask, request, jsonify
from config import (
    HOST, PORT, DOWNLOAD_PATH, YT_DLP_PATH,
    YT_DLP_OPTIONS, OUTPUT_TEMPLATE, LOG_FILE
)

app = Flask(__name__)

# Configure logging
handler = RotatingFileHandler(LOG_FILE, maxBytes=10000, backupCount=1)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
app.logger.addHandler(handler)
app.logger.setLevel(logging.INFO)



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


def start_download(url):
    """Start background download process."""
    output_path = f'{DOWNLOAD_PATH}/{OUTPUT_TEMPLATE}'

    cmd = [YT_DLP_PATH] + YT_DLP_OPTIONS + ['-o', output_path, url]

    subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True
    )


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

    # Start background download
    start_download(url)

    app.logger.info(f'Download started: {title}')

    response = {
        'status': 'started',
        'title': title
    }

    if duration:
        response['duration'] = duration

    return jsonify(response)


@app.route('/')
def index():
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
