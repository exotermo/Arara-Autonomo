
from pathlib import Path
import yt_dlp

PLAYLIST = "https://www.youtube.com/playlist?list=PL4611y5dP6MBUn1dNDqNiGy0LazNQo7Ll"

pasta = Path.home() / "musicas_mp3"
pasta.mkdir(parents=True, exist_ok=True)

opcoes = {
    "format": "bestaudio/best",
    "outtmpl": str(pasta / "%(title)s.%(ext)s"),
    "noplaylist": False,
    "ignoreerrors": True,
    "continuedl": True,
    "retries": 5,
    "download_archive": str(pasta / "baixadas.txt"),

    "postprocessors": [{
        "key": "FFmpegExtractAudio",
        "preferredcodec": "mp3",
        "preferredquality": "192",
    }],
}

with yt_dlp.YoutubeDL(opcoes) as ydl:
    resultado = ydl.download([PLAYLIST])

print(f"Arquivos MP3: {len(list(pasta.glob('*.mp3')))}")
print(f"Pasta: {pasta}")
