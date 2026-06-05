#!/usr/bin/env python3
"""Download Manager for tracking yt-dlp download progress."""

import subprocess
import threading
import re
import uuid
from datetime import datetime


class DownloadManager:
    """Manages yt-dlp downloads and tracks their progress in real-time."""

    def __init__(self, on_complete_callback=None):
        self.downloads = {}  # {id: {url, filename, progress, speed, eta, status, started_at}}
        self.lock = threading.Lock()
        self._on_complete = on_complete_callback

    def start_download(self, url, download_path, ytdlp_path, ytdlp_options, output_template):
        """Start a new download and return its ID."""
        download_id = str(uuid.uuid4())[:8]

        with self.lock:
            self.downloads[download_id] = {
                'url': url,
                'filename': None,
                'progress': 0,
                'speed': None,
                'eta': None,
                'status': 'starting',
                'started_at': datetime.now().isoformat(),
                'error': None,
            }

        thread = threading.Thread(
            target=self._run_download,
            args=(download_id, url, download_path, ytdlp_path, ytdlp_options, output_template),
        )
        thread.daemon = True
        thread.start()

        return download_id

    def _run_download(self, download_id, url, download_path, ytdlp_path, ytdlp_options, output_template):
        """Run the download in a background thread."""
        output_path = f'{download_path}/{output_template}'

        cmd = [ytdlp_path, '--newline'] + ytdlp_options + ['-o', output_path, url]

        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )

            with self.lock:
                self.downloads[download_id]['status'] = 'downloading'

            for line in process.stdout:
                self._parse_progress(download_id, line)

            process.wait()

            with self.lock:
                if process.returncode == 0:
                    self.downloads[download_id]['status'] = 'finished'
                    self.downloads[download_id]['progress'] = 100
                else:
                    self.downloads[download_id]['status'] = 'error'
                    self.downloads[download_id]['error'] = 'Download failed'

        except Exception as e:
            with self.lock:
                self.downloads[download_id]['status'] = 'error'
                self.downloads[download_id]['error'] = str(e)

        finally:
            self._maybe_notify()

    def _parse_progress(self, download_id, line):
        """Parse yt-dlp output to extract progress information."""
        progress_match = re.search(r'(\d+\.?\d*)%', line)
        speed_match = re.search(r'at\s+([\d.]+\w+/s)', line)
        eta_match = re.search(r'ETA\s+([\d:]+)', line)
        filename_match = re.search(r'Destination:\s+(.+)$', line)
        already_downloaded = re.search(r'has already been downloaded', line)

        with self.lock:
            if download_id not in self.downloads:
                return
            if progress_match:
                self.downloads[download_id]['progress'] = float(progress_match.group(1))
            if speed_match:
                self.downloads[download_id]['speed'] = speed_match.group(1)
            if eta_match:
                self.downloads[download_id]['eta'] = eta_match.group(1)
            if filename_match:
                self.downloads[download_id]['filename'] = filename_match.group(1).strip().split('/')[-1]
            if already_downloaded:
                self.downloads[download_id]['status'] = 'finished'
                self.downloads[download_id]['progress'] = 100

    def get_status(self, download_id=None):
        """Get status of a specific download or all downloads."""
        with self.lock:
            if download_id:
                return self.downloads.get(download_id)
            return dict(self.downloads)

    def _maybe_notify(self):
        """Fire the completion callback when no downloads are still active."""
        if not self._on_complete:
            return
        with self.lock:
            active = sum(
                1 for d in self.downloads.values()
                if d['status'] in ('starting', 'downloading')
            )
            finished = sum(
                1 for d in self.downloads.values()
                if d['status'] == 'finished'
            )
        if active == 0 and finished > 0:
            try:
                self._on_complete()
            except Exception as exc:
                print(f'Error in download completion callback: {exc}')
