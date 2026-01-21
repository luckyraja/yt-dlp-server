# YT-DLP Server Configuration

# Server settings
HOST = '0.0.0.0'  # Listen on all interfaces
PORT = 8888

# Paths
DOWNLOAD_PATH = '/Volumes/Rajdisk/cda'
YT_DLP_PATH = '/opt/homebrew/bin/yt-dlp'

# yt-dlp options
YT_DLP_OPTIONS = [
    '-f', 'best',           # Best quality single file
    '--no-playlist',        # Single video only
]

# Output template
OUTPUT_TEMPLATE = '%(title)s.%(ext)s'

LOG_FILE = '/Users/raja/yt-dlp-server.log'
