<div align="center">
  <img src="./favicon.svg" alt="Logo de NESS Link" width="96" height="96">
  <h1>
    NESS Link
  </h1>
  <p>
    Extractor moderno y veloz de enlaces de descarga directa para servicios de alojamiento populares, parte del ecosistema NESS.
  </p>

  <p>
    <img src="https://img.shields.io/badge/Despliegue-Vercel-black?style=for-the-badge&logo=vercel" alt="Desplegado en Vercel">
    <img src="https://img.shields.io/badge/Backend-Python-7496f5?style=for-the-badge&logo=python&logoColor=white" alt="Backend en Python">
    <img src="https://img.shields.io/badge/UI-NESS%20Design%20System-141518?style=for-the-badge" alt="NESS Design System">
    <img src="https://img.shields.io/badge/Licencia-MIT-green?style=for-the-badge" alt="Licencia MIT">
  </p>
</div>

---

## Características Principales

* **Soporte Multi-Servidor:** Compatible con Transfer.it, MediaFire, GoFile, PixelDrain, Buzzheavier, TeraBox, 1fichier, WeTransfer, SwissTransfer, GitHub, Yandex Disk, OneDrive, pCloud, KrakenFiles y más.
* **Gestión de Carpetas:** Procesa carpetas completas de Transfer.it, MediaFire y GoFile con copia individual o masiva.
* **Soporte de Contraseñas:** Maneja enlaces protegidos con el formato `enlace::contraseña`.
* **Diseño NESS:** Interfaz OLED oscura consistente con NESS Cloud (`#000000` / `#141518` / `#7496f5` / `#f072ad`), accesible por teclado (`Ctrl+K`), con detección de servidor en vivo e historial local.
* **Despliegue Serverless:** Listo para ejecutarse en Vercel sin dependencias pesadas.

## Cómo Usar

1. Abre **NESS Link** en tu navegador.
2. Pega el enlace del archivo o carpeta (puedes usar `Ctrl+K` o el botón **Pegar**).
3. Pulsa **Extraer enlace** para copiar o descargar directamente.

## Stack Técnico

* **Backend:** Python (Vercel Serverless Function en `api/generate.py`) + endpoint auxiliar Node.js (`api/mediafire.js`).
* **Frontend:** HTML5 semántico, CSS con tokens NESS y JavaScript nativo sin dependencias externas de runtime.
* **Scraping & APIs:** `requests`, `cloudscraper`, `lxml`, `urllib3`.
