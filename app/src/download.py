import os
import logging
import subprocess
from enum import Enum
from datetime import datetime

logger = logging.Logger("Downloader")

MUSIC = "music"

class Backends(Enum):
    ytdlp = "yt-dlp"

class Downloader:
    def __init__(self, backend = Backends.ytdlp):
        self.backend = backend
    
    def download(self, playlist: str):
        logger.info("Starting downloader")
        folder_name = f"{MUSIC}/{datetime.now().strftime("%Y-%m-%d")}"
        os.makedirs(folder_name, exist_ok=True)
        if self.backend == Backends.ytdlp:
            logger.info("selected YT-DLP as backend")
            cmd = [
                    "yt-dlp",
                    "-o", f"{folder_name}/%(channel)s - %(title)s.%(ext)s",
                    "-x", "--yes-playlist",
                    "--audio-format", "mp3", 
                    "--audio-quality", "0", 
                    playlist
            ]
            subprocess.run(cmd)
        logger.info("Download completed")
        return folder_name

if __name__ == "__main__":
    print("Downloading...")
    d = Downloader()
    d.download()
    print("finish")

