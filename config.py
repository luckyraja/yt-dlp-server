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

# Stash server settings
STASH_GRAPHQL_URL = 'http://100.115.160.89:9999/graphql'
STASH_API_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1aWQiOiJyYWoiLCJzdWIiOiJBUElLZXkiLCJpYXQiOjE3Njc5OTM3Mzl9.hgeSckXlfaVIFG2UwON33OjSVkzU7u1vWuigoZ6lT-8'
STASH_AUTO_SCAN = True  # Auto-scan when all downloads finish
STASH_AUTO_SCAN_DELAY = 5  # Seconds to wait after last download finishes
