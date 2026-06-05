# YT-DLP Server Configuration — yt-dlp-specific settings only.
# Shared credentials (Stash, qBittorrent, paths, Emp cookie) come from
# mediacore.load_config() via ~/.config/mediacore/config.toml.
import os

# Server settings
HOST = '0.0.0.0'
PORT = int(os.environ.get('PORT', 8888))

# Paths
YT_DLP_PATH = os.environ.get('YT_DLP_PATH', 'yt-dlp')

# yt-dlp options
YT_DLP_OPTIONS = [
    '-f', 'best',
    '--no-playlist',
]

# Output template
OUTPUT_TEMPLATE = '%(title)s.%(ext)s'

LOG_FILE = os.environ.get('LOG_FILE', '/app/logs/yt-dlp-server.log')
