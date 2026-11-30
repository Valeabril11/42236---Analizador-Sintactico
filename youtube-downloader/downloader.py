"""Motor de descarga basado en yt-dlp."""

from __future__ import annotations

import os
import re
import shutil
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Optional

import yt_dlp

ProgressCallback = Callable[[float, str], None]
StatusCallback = Callable[[str], None]

YOUTUBE_URL_RE = re.compile(
    r"^(https?://)?(www\.)?"
    r"(youtube\.com/(watch\?v=|shorts/|playlist\?list=|live/)|youtu\.be/)"
    r"[\w\-?=&%./]+$",
    re.IGNORECASE,
)

VIDEO_QUALITY_FORMATS = {
    "Mejor disponible": "bv*+ba/b",
    "1080p": "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b",
    "720p": "bv*[height<=720]+ba/b[height<=720]/bv*+ba/b",
    "480p": "bv*[height<=480]+ba/b[height<=480]/bv*+ba/b",
}

AUDIO_QUALITY_OPTS = {
    "Mejor calidad": "0",
    "320 kbps": "320",
    "192 kbps": "192",
}


class DownloadError(Exception):
    """Error amigable para mostrar en la GUI."""


def app_data_dir() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path.home() / ".local" / "share"
    path = base / "YTDescargador"
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_ffmpeg(status_cb: Optional[StatusCallback] = None) -> Optional[str]:
    """Devuelve la carpeta con ffmpeg si está disponible o se pudo descargar."""
    existing = shutil.which("ffmpeg")
    if existing:
        return str(Path(existing).parent)

    tools = app_data_dir() / "tools"
    ffmpeg_exe = tools / "ffmpeg.exe"
    if ffmpeg_exe.exists():
        return str(tools)

    # En Linux/mac (desarrollo) no intentamos el zip de Windows.
    if sys.platform != "win32" and not getattr(sys, "frozen", False):
        if existing:
            return str(Path(existing).parent)
        return None

    tools.mkdir(parents=True, exist_ok=True)
    url = (
        "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/"
        "ffmpeg-master-latest-win64-gpl.zip"
    )
    zip_path = tools / "ffmpeg.zip"
    try:
        if status_cb:
            status_cb("Descargando FFmpeg (solo la primera vez)…")
        urllib.request.urlretrieve(url, zip_path)
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                name = Path(member).name.lower()
                if name in ("ffmpeg.exe", "ffprobe.exe"):
                    target = tools / Path(member).name
                    with zf.open(member) as src, open(target, "wb") as dst:
                        shutil.copyfileobj(src, dst)
        zip_path.unlink(missing_ok=True)
        if ffmpeg_exe.exists():
            return str(tools)
    except Exception as exc:  # noqa: BLE001
        zip_path.unlink(missing_ok=True)
        raise DownloadError(
            "No se pudo obtener FFmpeg, necesario para convertir a MP3.\n"
            f"Detalle: {exc}"
        ) from exc
    return None


def validate_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        raise DownloadError("Pegá una URL de YouTube.")
    if not YOUTUBE_URL_RE.match(url):
        raise DownloadError(
            "La URL no parece ser de YouTube.\n"
            "Ejemplo: https://www.youtube.com/watch?v=..."
        )
    return url


def _friendly_error(exc: BaseException) -> DownloadError:
    msg = str(exc).lower()
    name = type(exc).__name__

    if isinstance(exc, urllib.error.URLError) or "urlopen" in msg:
        return DownloadError(
            "Sin conexión a Internet o el servidor no responde.\n"
            "Revisá tu red e intentá de nuevo."
        )
    if "private video" in msg or "private" in msg and "video" in msg:
        return DownloadError("Este video es privado y no se puede descargar.")
    if "video unavailable" in msg or "unavailable" in msg:
        return DownloadError("El video no está disponible.")
    if "sign in" in msg or "login required" in msg or "members-only" in msg:
        return DownloadError("Este contenido requiere inicio de sesión o es solo para miembros.")
    if "http error 404" in msg or "not found" in msg:
        return DownloadError("No se encontró el video (404). Verificá la URL.")
    if "http error 403" in msg or "forbidden" in msg:
        return DownloadError("Acceso denegado al video (403). Puede estar restringido.")
    if "unsupported url" in msg or "no suitable" in msg:
        return DownloadError("URL no válida o no compatible con YouTube.")
    if "network" in msg or "getaddrinfo" in msg or "timed out" in msg or "timeout" in msg:
        return DownloadError(
            "Error de red: sin Internet o la conexión se cortó.\n"
            "Revisá tu conexión e intentá de nuevo."
        )
    if isinstance(exc, DownloadError):
        return exc
    return DownloadError(f"Error al descargar ({name}):\n{exc}")


def download(
    url: str,
    output_dir: str,
    mode: str,
    quality: str,
    progress_cb: Optional[ProgressCallback] = None,
    status_cb: Optional[StatusCallback] = None,
) -> str:
    """
    Descarga video o audio.
    mode: 'video' | 'audio'
    Devuelve la ruta del archivo final (o carpeta de salida).
    """
    url = validate_url(url)
    out = Path(output_dir)
    if not out.exists() or not out.is_dir():
        raise DownloadError("La carpeta de destino no existe.")

    last_filename: dict[str, str] = {"path": ""}

    def hook(d: dict) -> None:
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            pct = (downloaded / total * 100.0) if total else 0.0
            speed = d.get("speed")
            speed_txt = ""
            if speed:
                if speed > 1024 * 1024:
                    speed_txt = f" — {speed / 1024 / 1024:.1f} MB/s"
                else:
                    speed_txt = f" — {speed / 1024:.0f} KB/s"
            if progress_cb:
                progress_cb(pct, f"Descargando… {pct:.0f}%{speed_txt}")
        elif status == "finished":
            last_filename["path"] = d.get("filename") or last_filename["path"]
            if progress_cb:
                progress_cb(100.0, "Procesando archivo…")
        elif status == "error":
            if status_cb:
                status_cb("Error durante la descarga.")

    ydl_opts: dict = {
        "outtmpl": str(out / "%(title)s.%(ext)s"),
        "progress_hooks": [hook],
        "noprogress": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 3,
        "fragment_retries": 3,
        # Fragmentos concurrentes por defecto de yt-dlp (rápido).
        "concurrent_fragment_downloads": 8,
        "ignoreerrors": False,
        "noplaylist": True,
    }

    if mode == "audio":
        ffmpeg_dir = ensure_ffmpeg(status_cb)
        if ffmpeg_dir:
            ydl_opts["ffmpeg_location"] = ffmpeg_dir
        elif shutil.which("ffmpeg") is None:
            raise DownloadError(
                "FFmpeg es necesario para descargar audio en MP3 y no está disponible."
            )

        preferred = AUDIO_QUALITY_OPTS.get(quality, "0")
        ydl_opts.update(
            {
                "format": "bestaudio/best",
                # Equivalente a: yt-dlp -x --audio-format mp3
                "postprocessors": [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": preferred,
                    }
                ],
            }
        )
    else:
        # Video: sin post-procesado extra; merge solo si el formato lo requiere.
        ydl_opts["format"] = VIDEO_QUALITY_FORMATS.get(
            quality, VIDEO_QUALITY_FORMATS["Mejor disponible"]
        )
        ydl_opts["merge_output_format"] = "mp4"
        ffmpeg_dir = None
        try:
            if sys.platform == "win32" or getattr(sys, "frozen", False):
                ffmpeg_dir = ensure_ffmpeg(status_cb)
            elif shutil.which("ffmpeg"):
                ffmpeg_dir = str(Path(shutil.which("ffmpeg")).parent)
        except DownloadError:
            ffmpeg_dir = None
        if ffmpeg_dir:
            ydl_opts["ffmpeg_location"] = ffmpeg_dir

    if status_cb:
        status_cb("Iniciando descarga…")

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if info is None:
                raise DownloadError("No se pudo obtener información del video.")
            # Resolver ruta final
            requested = ydl.prepare_filename(info)
            if mode == "audio":
                final = str(Path(requested).with_suffix(".mp3"))
            else:
                # Tras merge puede ser .mp4
                base = Path(requested)
                candidates = [
                    base,
                    base.with_suffix(".mp4"),
                    base.with_suffix(".mkv"),
                    base.with_suffix(".webm"),
                ]
                final = next((str(c) for c in candidates if c.exists()), last_filename["path"] or str(base))
            if progress_cb:
                progress_cb(100.0, "¡Descarga completa!")
            return final
    except DownloadError:
        raise
    except yt_dlp.utils.DownloadError as exc:
        raise _friendly_error(exc) from exc
    except Exception as exc:  # noqa: BLE001
        raise _friendly_error(exc) from exc
