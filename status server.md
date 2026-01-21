# Implementation Guide: Download Progress Frontend

## Overview

Add real-time download progress tracking with a simple web UI. Uses in-memory state (no database) and polling (no websockets).

---

## Step 1: Create a Download Manager Class

**File:** `download_manager.py`

```python
import subprocess
import threading
import re
import uuid
from datetime import datetime

class DownloadManager:
    def __init__(self):
        self.downloads = {}  # {id: {url, filename, progress, speed, eta, status, started_at}}

    def start_download(self, url, download_path, ytdlp_path):
        download_id = str(uuid.uuid4())[:8]
        self.downloads[download_id] = {
            'url': url,
            'filename': None,
            'progress': 0,
            'speed': None,
            'eta': None,
            'status': 'starting',  # starting, downloading, finished, error
            'started_at': datetime.now().isoformat(),
            'error': None
        }

        thread = threading.Thread(
            target=self._run_download,
            args=(download_id, url, download_path, ytdlp_path)
        )
        thread.daemon = True
        thread.start()

        return download_id

    def _run_download(self, download_id, url, download_path, ytdlp_path):
        # Implementation in Step 2
        pass

    def get_status(self, download_id=None):
        if download_id:
            return self.downloads.get(download_id)
        return self.downloads
```

---

## Step 2: Parse yt-dlp Output in Real-Time

**Add to `_run_download` method:**

```python
def _run_download(self, download_id, url, download_path, ytdlp_path):
    cmd = [
        ytdlp_path,
        '--newline',  # Important: outputs progress on separate lines
        '-o', f'{download_path}/%(title)s.%(ext)s',
        url
    ]

    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )

        self.downloads[download_id]['status'] = 'downloading'

        for line in process.stdout:
            self._parse_progress(download_id, line)

        process.wait()

        if process.returncode == 0:
            self.downloads[download_id]['status'] = 'finished'
            self.downloads[download_id]['progress'] = 100
        else:
            self.downloads[download_id]['status'] = 'error'

    except Exception as e:
        self.downloads[download_id]['status'] = 'error'
        self.downloads[download_id]['error'] = str(e)

def _parse_progress(self, download_id, line):
    # Match: [download]  45.2% of 150.00MiB at 2.50MiB/s ETA 00:35
    progress_match = re.search(r'(\d+\.?\d*)%', line)
    speed_match = re.search(r'at\s+([\d.]+\w+/s)', line)
    eta_match = re.search(r'ETA\s+([\d:]+)', line)

    # Match: [download] Destination: filename.mp4
    filename_match = re.search(r'Destination:\s+(.+)$', line)

    if progress_match:
        self.downloads[download_id]['progress'] = float(progress_match.group(1))
    if speed_match:
        self.downloads[download_id]['speed'] = speed_match.group(1)
    if eta_match:
        self.downloads[download_id]['eta'] = eta_match.group(1)
    if filename_match:
        self.downloads[download_id]['filename'] = filename_match.group(1).split('/')[-1]
```

---

## Step 3: Update server.py

**Modify `server.py` to use the manager and add status endpoint:**

```python
from flask import Flask, request, jsonify, render_template
from download_manager import DownloadManager
from config import DOWNLOAD_PATH, YT_DLP_PATH, HOST, PORT

app = Flask(__name__)
manager = DownloadManager()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/download')
def download():
    url = request.args.get('url')
    if not url:
        return jsonify({'error': 'No URL provided'}), 400

    download_id = manager.start_download(url, DOWNLOAD_PATH, YT_DLP_PATH)
    return jsonify({'status': 'started', 'id': download_id})

@app.route('/status')
def status():
    download_id = request.args.get('id')
    return jsonify(manager.get_status(download_id))

if __name__ == '__main__':
    app.run(host=HOST, port=PORT)
```

---

## Step 4: Create the Frontend

**File:** `templates/index.html`

```html
<!DOCTYPE html>
<html>
<head>
    <title>Downloads</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: -apple-system, sans-serif; max-width: 600px; margin: 20px auto; padding: 0 20px; }
        .download { background: #f5f5f5; border-radius: 8px; padding: 15px; margin: 10px 0; }
        .filename { font-weight: bold; word-break: break-all; }
        .progress-bar { background: #ddd; border-radius: 4px; height: 20px; margin: 10px 0; }
        .progress-fill { background: #4CAF50; height: 100%; border-radius: 4px; transition: width 0.3s; }
        .status { font-size: 12px; color: #666; }
        .error { color: #f44336; }
        .finished .progress-fill { background: #2196F3; }
    </style>
</head>
<body>
    <h1>Downloads</h1>
    <div id="downloads"></div>

    <script>
        function updateStatus() {
            fetch('/status')
                .then(r => r.json())
                .then(data => {
                    const container = document.getElementById('downloads');
                    if (Object.keys(data).length === 0) {
                        container.innerHTML = '<p>No active downloads</p>';
                        return;
                    }

                    container.innerHTML = Object.entries(data)
                        .sort((a, b) => b[1].started_at.localeCompare(a[1].started_at))
                        .map(([id, d]) => `
                            <div class="download ${d.status}">
                                <div class="filename">${d.filename || d.url}</div>
                                <div class="progress-bar">
                                    <div class="progress-fill" style="width: ${d.progress}%"></div>
                                </div>
                                <div class="status">
                                    ${d.progress.toFixed(1)}%
                                    ${d.speed ? '• ' + d.speed : ''}
                                    ${d.eta ? '• ETA ' + d.eta : ''}
                                    • ${d.status}
                                </div>
                                ${d.error ? `<div class="error">${d.error}</div>` : ''}
                            </div>
                        `).join('');
                });
        }

        updateStatus();
        setInterval(updateStatus, 1000);
    </script>
</body>
</html>
```

---

## Step 5: Project Structure Update

```
yt-dlp-server/
├── server.py              # Updated with /status endpoint
├── download_manager.py    # New: handles downloads + progress
├── config.py              # Unchanged
├── templates/
│   └── index.html         # New: progress UI
├── requirements.txt       # Unchanged (Flask is enough)
└── ...
```

---

## Step 6: Testing Checklist

1. **Start server:** `python3 server.py`
2. **Open UI:** `http://192.168.1.22:8888/`
3. **Trigger download:** Use bookmarklet or `curl "http://192.168.1.22:8888/download?url=VIDEO_URL"`
4. **Watch progress:** UI should update every second
5. **Verify completion:** Status changes to "finished"
6. **Test error:** Try an invalid URL, confirm error displays

---

## Limitations of This Basic Version

- **No persistence:** Downloads list clears on server restart
- **No cleanup:** Old finished downloads stay in memory forever
- **No cancellation:** Can't stop a download once started
- **Single server:** Progress lost if you restart during download

---

## Optional Enhancements (Later)

| Feature | Effort |
|---------|--------|
| Auto-clear finished downloads after 1 hour | Easy |
| Add manual URL input form to UI | Easy |
| Cancel button | Medium |
| SQLite persistence | Medium |
| Desktop notifications on complete | Medium |
