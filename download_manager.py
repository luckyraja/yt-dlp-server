#!/usr/bin/env python3
"""Download Manager for tracking yt-dlp download progress."""

import subprocess
import threading
import re
import uuid
import time
from datetime import datetime


class DownloadManager:
    """Manages downloads and tracks their progress in real-time."""

    def __init__(self, on_all_complete_callback=None, auto_scan_enabled=False, auto_scan_delay=5):
        self.downloads = {}  # {id: {url, filename, progress, speed, eta, status, started_at}}
        self.lock = threading.Lock()
        self.on_all_complete_callback = on_all_complete_callback
        self.auto_scan_enabled = auto_scan_enabled
        self.auto_scan_delay = auto_scan_delay
        self.scan_timer = None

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
                'error': None
            }

        thread = threading.Thread(
            target=self._run_download,
            args=(download_id, url, download_path, ytdlp_path, ytdlp_options, output_template)
        )
        thread.daemon = True
        thread.start()

        return download_id

    def _run_download(self, download_id, url, download_path, ytdlp_path, ytdlp_options, output_template):
        """Run the download in a background thread."""
        output_path = f'{download_path}/{output_template}'

        cmd = [
            ytdlp_path,
            '--newline',  # Output progress on separate lines for easier parsing
        ] + ytdlp_options + ['-o', output_path, url]

        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True
            )

            with self.lock:
                self.downloads[download_id]['status'] = 'downloading'

            # Read output line by line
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
            # Check if all downloads are complete
            self._check_all_downloads_complete()

    def _parse_progress(self, download_id, line):
        """Parse yt-dlp output to extract progress information."""
        # Match: [download]  45.2% of 150.00MiB at 2.50MiB/s ETA 00:35
        progress_match = re.search(r'(\d+\.?\d*)%', line)
        speed_match = re.search(r'at\s+([\d.]+\w+/s)', line)
        eta_match = re.search(r'ETA\s+([\d:]+)', line)

        # Match: [download] Destination: /path/to/filename.mp4
        filename_match = re.search(r'Destination:\s+(.+)$', line)

        # Match: [download] /path/to/filename.mp4 has already been downloaded
        already_downloaded_match = re.search(r'has already been downloaded', line)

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
                filename = filename_match.group(1).strip()
                # Extract just the filename from the full path
                self.downloads[download_id]['filename'] = filename.split('/')[-1]

            if already_downloaded_match:
                self.downloads[download_id]['status'] = 'finished'
                self.downloads[download_id]['progress'] = 100

    def get_status(self, download_id=None):
        """Get status of a specific download or all downloads."""
        with self.lock:
            if download_id:
                return self.downloads.get(download_id)
            return dict(self.downloads)  # Return a copy to avoid threading issues

    def _check_all_downloads_complete(self):
        """Check if all downloads are complete and trigger callback if needed."""
        if not self.auto_scan_enabled or not self.on_all_complete_callback:
            return

        with self.lock:
            # Count active downloads (starting or downloading)
            active_count = sum(
                1 for d in self.downloads.values()
                if d['status'] in ('starting', 'downloading')
            )

            # Count successful downloads
            finished_count = sum(
                1 for d in self.downloads.values()
                if d['status'] == 'finished'
            )

            # If no active downloads and at least one finished, schedule callback
            if active_count == 0 and finished_count > 0:
                # Cancel any existing timer
                if self.scan_timer:
                    self.scan_timer.cancel()

                # Schedule new timer
                self.scan_timer = threading.Timer(
                    self.auto_scan_delay,
                    self._trigger_callback
                )
                self.scan_timer.daemon = True
                self.scan_timer.start()

    def _trigger_callback(self):
        """Execute the callback and clear finished downloads."""
        if self.on_all_complete_callback:
            try:
                self.on_all_complete_callback()
            except Exception as e:
                print(f"Error in auto-scan callback: {e}")
