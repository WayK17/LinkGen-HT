<div align="center">
  <img src="./favicon.svg" alt="Logo de NESS Link" width="96" height="96">
  <h1>
    NESS Link
  </h1>
  <p>
    Extractor moderno y veloz de enlaces de descarga directa para servicios de alojamiento, transferencia y plataformas de video, parte del ecosistema NESS.
  </p>

  <p>
    <img src="https://img.shields.io/badge/Deploy-Vercel%20%7C%20VPS%20%7C%20Docker-black?style=for-the-badge" alt="Despliegue flexible">
    <img src="https://img.shields.io/badge/Backend-Python-7496f5?style=for-the-badge&logo=python&logoColor=white" alt="Backend en Python">
    <img src="https://img.shields.io/badge/UI-NESS%20Design%20System-141518?style=for-the-badge" alt="NESS Design System">
    <img src="https://img.shields.io/badge/Licencia-MIT-green?style=for-the-badge" alt="Licencia MIT">
  </p>
</div>

---

## Características Principales

* **Soporte Multi-Servidor:** Transfer.it, MediaFire, GoFile, PixelDrain, Buzzheavier (`bzzhr.co/to`), TeraBox, GDFlix, HubDrive, HubCloud, SourceForge, 1fichier, WeTransfer, SwissTransfer, GitHub, Yandex Disk, OneDrive, pCloud, KrakenFiles, Streamtape, Instagram y más.
* **Motor Universal de Video (`yt-dlp`, opcional en VPS/Docker):** Extrae enlaces directos de +1,000 sitios (YouTube, TikTok, X/Twitter, Facebook, Reddit, Vimeo, SoundCloud…) en modo `download=False` sin ocupar disco.
* **Soporte Debrid Opcional (`AllDebrid` / `Debrid-Link`):** Desbloquea servidores premium y enlaces `magnet:` configurando tu API key.
* **Gestión de Carpetas y Contraseñas:** Carpetas completas con copia individual o masiva y panel dedicado para contraseñas (`enlace::contraseña`).
* **Diseño NESS:** Interfaz OLED oscura consistente con NESS Cloud (`#000000` / `#141518` / `#7496f5` / `#f072ad`), adaptada a escritorio y móvil.

---

## Despliegue

### 1. VPS / Docker / Servidor propio (Recomendado — modo completo con `yt-dlp` y sin timeouts serverless)

```bash
docker build -t ness-link .
docker run -d -p 8080:8080 --name ness-link \
  -e TERABOX_NDUS="tu_cookie_ndus" \
  -e ALLDEBRID_API_KEY="tu_api_key_opcional" \
  ness-link
```

O directamente con Python:

```bash
pip install -r requirements-server.txt
python server.py
```

Expone el frontend en `/` , la API en `/api/generate?url=...` y el chequeo de salud en `/health` (ideal detrás de Cloudflare Tunnel o Nginx).

### 2. Vercel (Serverless ligero)

Conecta el repositorio a Vercel; usa automáticamente `requirements.txt` y `api/generate.py`.

---

## Variables de Entorno (Opcionales)

| Variable | Uso |
|---|---|
| `TERABOX_NDUS` | Cookie `ndus` de TeraBox para generar enlaces directos rápidos desde CDN. |
| `ALLDEBRID_API_KEY` | API key de AllDebrid para desbloquear hosters premium y enlaces `magnet:`. |
| `ALLDEBRID_TIMEOUT` | Tiempo máximo de espera (segundos) para magnets en AllDebrid (por defecto `120`). |
| `DEBRID_LINK_API` | Access token opcional de Debrid-Link. |
| `YTDLP_COOKIES_FILE` | Ruta a un archivo `cookies.txt` opcional para `yt-dlp` en VPS/Docker. |
| `HOST` / `PORT` | Dirección y puerto para `server.py` (por defecto `0.0.0.0:8080`). |
