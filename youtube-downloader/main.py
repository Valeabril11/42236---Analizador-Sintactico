#!/usr/bin/env python3
"""YT Descargador — interfaz gráfica simple en español."""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from downloader import (
    AUDIO_QUALITY_OPTS,
    VIDEO_QUALITY_FORMATS,
    DownloadError,
    download,
)

APP_TITLE = "YT Descargador"
DEFAULT_DIR = str(Path.home() / "Downloads")


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("560x420")
        self.minsize(480, 380)
        self.resizable(True, True)

        self.mode = tk.StringVar(value="video")
        self.quality = tk.StringVar(value="Mejor disponible")
        self.folder = tk.StringVar(value=DEFAULT_DIR)
        self.status = tk.StringVar(value="Listo. Pegá una URL de YouTube.")
        self._busy = False

        self._build_ui()
        self._on_mode_change()

    def _build_ui(self) -> None:
        pad = {"padx": 12, "pady": 6}
        root = ttk.Frame(self, padding=12)
        root.pack(fill=tk.BOTH, expand=True)

        ttk.Label(root, text=APP_TITLE, font=("Segoe UI", 16, "bold")).pack(
            anchor=tk.W, **pad
        )
        ttk.Label(
            root,
            text="Descargá videos o música de YouTube de forma rápida.",
        ).pack(anchor=tk.W, padx=12)

        # URL
        url_frame = ttk.LabelFrame(root, text="URL de YouTube", padding=8)
        url_frame.pack(fill=tk.X, **pad)
        self.url_entry = ttk.Entry(url_frame)
        self.url_entry.pack(fill=tk.X)
        self.url_entry.focus()

        # Modo
        mode_frame = ttk.LabelFrame(root, text="Tipo de descarga", padding=8)
        mode_frame.pack(fill=tk.X, **pad)
        ttk.Radiobutton(
            mode_frame,
            text="Video",
            variable=self.mode,
            value="video",
            command=self._on_mode_change,
        ).pack(side=tk.LEFT, padx=(0, 16))
        ttk.Radiobutton(
            mode_frame,
            text="Audio (MP3)",
            variable=self.mode,
            value="audio",
            command=self._on_mode_change,
        ).pack(side=tk.LEFT)

        # Calidad
        q_frame = ttk.LabelFrame(root, text="Calidad", padding=8)
        q_frame.pack(fill=tk.X, **pad)
        self.quality_combo = ttk.Combobox(
            q_frame, textvariable=self.quality, state="readonly"
        )
        self.quality_combo.pack(fill=tk.X)

        # Carpeta
        folder_frame = ttk.LabelFrame(root, text="Guardar en", padding=8)
        folder_frame.pack(fill=tk.X, **pad)
        row = ttk.Frame(folder_frame)
        row.pack(fill=tk.X)
        ttk.Entry(row, textvariable=self.folder).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8)
        )
        ttk.Button(row, text="Elegir carpeta…", command=self._pick_folder).pack(
            side=tk.RIGHT
        )

        # Botón
        self.btn = ttk.Button(root, text="Descargar", command=self._start_download)
        self.btn.pack(fill=tk.X, padx=12, pady=10)

        # Progreso / estado
        self.progress = ttk.Progressbar(root, mode="determinate", maximum=100)
        self.progress.pack(fill=tk.X, padx=12, pady=(0, 6))
        ttk.Label(root, textvariable=self.status, wraplength=520).pack(
            anchor=tk.W, padx=12
        )

    def _on_mode_change(self) -> None:
        if self.mode.get() == "audio":
            values = list(AUDIO_QUALITY_OPTS.keys())
            self.quality.set("Mejor calidad")
        else:
            values = list(VIDEO_QUALITY_FORMATS.keys())
            self.quality.set("Mejor disponible")
        self.quality_combo["values"] = values

    def _pick_folder(self) -> None:
        chosen = filedialog.askdirectory(
            title="Elegí la carpeta de destino",
            initialdir=self.folder.get() or DEFAULT_DIR,
        )
        if chosen:
            self.folder.set(chosen)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.btn.configure(state=state)
        self.url_entry.configure(state=state)

    def _ui_progress(self, pct: float, text: str) -> None:
        self.after(0, lambda: self._apply_progress(pct, text))

    def _apply_progress(self, pct: float, text: str) -> None:
        self.progress["value"] = max(0.0, min(100.0, pct))
        self.status.set(text)

    def _start_download(self) -> None:
        if self._busy:
            return
        url = self.url_entry.get().strip()
        folder = self.folder.get().strip()
        mode = self.mode.get()
        quality = self.quality.get()

        self.progress["value"] = 0
        self.status.set("Preparando…")
        self._set_busy(True)

        def worker() -> None:
            try:
                path = download(
                    url=url,
                    output_dir=folder,
                    mode=mode,
                    quality=quality,
                    progress_cb=self._ui_progress,
                    status_cb=lambda t: self.after(0, lambda: self.status.set(t)),
                )
                self.after(0, lambda: self._on_success(path))
            except DownloadError as exc:
                self.after(0, lambda: self._on_error(str(exc)))
            except Exception as exc:  # noqa: BLE001
                self.after(
                    0,
                    lambda: self._on_error(
                        f"Ocurrió un error inesperado:\n{exc}"
                    ),
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_success(self, path: str) -> None:
        self._set_busy(False)
        self.progress["value"] = 100
        name = Path(path).name if path else "archivo"
        self.status.set(f"Listo: {name}")
        messagebox.showinfo(
            APP_TITLE,
            f"Descarga completada.\n\n{path}",
        )

    def _on_error(self, message: str) -> None:
        self._set_busy(False)
        self.progress["value"] = 0
        self.status.set("Error. Revisá el mensaje.")
        messagebox.showerror(APP_TITLE, message)


def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
