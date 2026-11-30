# YT Descargador

Aplicación de escritorio para Windows que descarga **videos** y **audio (MP3)** de YouTube, con interfaz en español. Usa [yt-dlp](https://github.com/yt-dlp/yt-dlp) como motor.

## Características

- Pegá una URL de YouTube
- Elegí **Video** o **Audio (MP3)**
- Selector de calidad (mejor / 1080p / 720p / 480p o 320k / 192k)
- Elegí la carpeta de destino
- Barra de progreso y mensajes de error claros
- Sin publicidad ni analítica; solo se conecta a YouTube / yt-dlp (y FFmpeg la primera vez para MP3)

## Estructura del proyecto

```
youtube-downloader/
├── main.py                 # Interfaz gráfica (tkinter, español)
├── downloader.py           # Motor yt-dlp + manejo de errores
├── requirements.txt
├── YTDescargador.spec      # Spec de PyInstaller
├── build.bat               # Compilación en Windows
├── .gitignore
└── README.md
```

## Uso (desarrollo)

```bash
pip install -r requirements.txt
python main.py
```

Para audio MP3 necesitás FFmpeg en el PATH (en Windows el programa puede descargarlo solo la primera vez).

## Compilar el .exe (Windows)

Comando exacto de PyInstaller usado:

```bat
python -m PyInstaller --onefile --noconsole --name YTDescargador --hidden-import yt_dlp --noconfirm --clean main.py
```

Equivalente con el `.spec`:

```bat
python -m PyInstaller --noconfirm --clean YTDescargador.spec
```

También podés ejecutar `build.bat`.

### Resultado del build

| Campo | Valor |
|--------|--------|
| Archivo | `dist/YTDescargador.exe` |
| Tamaño | **17.62 MB** |
| Tipo | PE32+ GUI x86-64 (Windows 64-bit) |
| Estado | **Build exitoso** (PyInstaller 6.22.3 + Python 3.12.7) |

Avisos no bloqueantes durante el build: `curl_cffi` / `yt_dlp_ejs` no empaquetados como data (opcionales de yt-dlp).

## Requisitos del .exe

- Windows 10/11 de 64 bits
- Conexión a Internet
- No hace falta instalar Python
- Para MP3, la primera vez puede descargar FFmpeg automáticamente
