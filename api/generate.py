# api/generate.py (Versión Completa y Corregida)

# ===============================================================
#  IMPORTS COMPLETOS Y CORREGIDOS
# ===============================================================
from http.server import BaseHTTPRequestHandler
import json
from functools import lru_cache
from urllib.parse import urlparse, parse_qs, quote
from re import findall, match, search, sub
from json import loads
from lxml.etree import HTML
from cloudscraper import create_scraper
from hashlib import sha256
from http.cookiejar import MozillaCookieJar
from os import environ, path as ospath
from requests import Session, post, get
from requests.adapters import HTTPAdapter
from time import sleep, time
from urllib3.util.retry import Retry
from uuid import uuid4
from base64 import b64decode, b64encode

# ===============================================================
#  PIEZAS AUXILIARES NECESARIAS
# ===============================================================
class DirectDownloadLinkException(Exception):
    pass

class Config:
    FILELION_API = environ.get("FILELION_API", "")
    STREAMWISH_API = environ.get("STREAMWISH_API", "")
    DEBRID_LINK_API = environ.get("DEBRID_LINK_API", "")
    ALLDEBRID_API_KEY = environ.get("ALLDEBRID_API_KEY", "")
    ALLDEBRID_TIMEOUT = int(environ.get("ALLDEBRID_TIMEOUT", "120"))
    INSTADL_API = environ.get("INSTADL_API", "")
    YTDLP_COOKIES_FILE = environ.get("YTDLP_COOKIES_FILE", "")

PASSWORD_ERROR_MESSAGE = "Este enlace está protegido por contraseña. Por favor, usa el formato: {0}::contraseña"
user_agent = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0")

# Definimos las funciones que faltaban
def speed_string_to_bytes(size_string):
    size_string = str(size_string).lower()
    if 'kb' in size_string: return float(size_string.replace('kb','').strip()) * 1024
    elif 'mb' in size_string: return float(size_string.replace('mb','').strip()) * 1024 * 1024
    elif 'gb' in size_string: return float(size_string.replace('gb','').strip()) * 1024 * 1024 * 1024
    elif 'tb' in size_string: return float(size_string.replace('tb','').strip()) * 1024 * 1024 * 1024 * 1024
    return 0


def is_share_link(link: str):
    return bool(match(r'https?:\/\/.+\.gdtot\.\S+|https?:\/\/(filepress|filebee|appdrive|driveapp|gdflix|driveseed|driveace|drivepro)\.\S+', link))


# ===============================================================
#  INICIO DEL CÓDIGO COMPLETO DE SCRAPERS
# ===============================================================

# --- PEGA AQUÍ TODAS LAS FUNCIONES DEL SCRIPT ORIGINAL ---
# (Ej: fireload, mediafire, mediafireFolder, gofile, terabox, etc.)
# Por favor, asegúrate de que todas las funciones desde 'def buzzheavier(url):'
# hasta el final del script que encontraste estén aquí.
# Por motivos de brevedad, no pego el script de 2000 líneas otra vez,
# pero tu archivo debe contenerlo completo.

# Ejemplo de cómo debe verse el inicio de las funciones:

def fireload(url):
    """
    Extrae el enlace directo de descarga de Fireload
    Incluye detección de anti-bot y necesidad de JavaScript
    """
    # Asegúrate de que estos imports estén en la parte superior del archivo
    from cloudscraper import create_scraper
    from re import search
    from json import loads
    import time
    from urllib.parse import urljoin
    
    try:
        # Crear sesión con cloudscraper
        session = create_scraper()
        
        # Configurar headers para simular un navegador real
        # IMPORTANTE: Eliminamos Accept-Encoding para evitar problemas de decodificación
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9,es;q=0.8',
            # 'Accept-Encoding': 'gzip, deflate, br',  # COMENTADO para evitar compresión
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none', 
            'Sec-Fetch-User': '?1',
            'Cache-Control': 'max-age=0'
        })
        
        print(f"FIRELOAD DEBUG: Accediendo a la URL inicial: {url}")
        
        # --- Paso 1: Obtener la página inicial ---
        initial_response = session.get(url, timeout=30, allow_redirects=True)
        
        if initial_response.status_code != 200:
            raise DirectDownloadLinkException(
                f"Error al acceder a la página inicial de Fireload. Código: {initial_response.status_code}"
            )

        # --- Verificar y decodificar el contenido ---
        print(f"FIRELOAD DEBUG: Response encoding: {initial_response.encoding}")
        print(f"FIRELOAD DEBUG: Content-Type: {initial_response.headers.get('Content-Type', 'No especificado')}")
        print(f"FIRELOAD DEBUG: Content-Encoding: {initial_response.headers.get('Content-Encoding', 'No especificado')}")
        
        # Intentar obtener el texto de diferentes maneras
        try:
            # Método 1: Usar .text (debería manejar la codificación automáticamente)
            html_content = initial_response.text
            print(f"FIRELOAD DEBUG: Longitud del contenido HTML: {len(html_content)}")
            
            # Verificar si el contenido se decodificó correctamente
            if html_content.startswith('<!DOCTYPE') or html_content.startswith('<html'):
                print("FIRELOAD DEBUG: ✅ HTML decodificado correctamente")
            else:
                print("FIRELOAD DEBUG: ⚠️  HTML no parece estar bien decodificado")
                
                # Método 2: Decodificar manualmente
                try:
                    import gzip
                    html_content = gzip.decompress(initial_response.content).decode('utf-8')
                    print("FIRELOAD DEBUG: ✅ Contenido decodificado manualmente con gzip")
                except:
                    # Método 3: Usar bytes directamente
                    try:
                        html_content = initial_response.content.decode('utf-8', errors='ignore')
                        print("FIRELOAD DEBUG: ✅ Contenido decodificado desde bytes")
                    except:
                        print("FIRELOAD DEBUG: ❌ No se pudo decodificar el contenido")
                        raise DirectDownloadLinkException("No se pudo decodificar el contenido HTML")
        
        except Exception as decode_error:
            print(f"FIRELOAD DEBUG: Error decodificando: {decode_error}")
            raise DirectDownloadLinkException(f"Error decodificando respuesta: {decode_error}")
        
        print("FIRELOAD DEBUG: Página inicial obtenida correctamente")
        
        # Debug: Mostrar las primeras líneas del HTML para verificar
        html_preview = html_content[:200].replace('\n', '\\n')
        print(f"FIRELOAD DEBUG: Vista previa HTML: {html_preview}")
        
        # Verificar si realmente es HTML válido
        if not any(tag in html_content.lower() for tag in ['<html', '<head', '<body', '<div']):
            print("FIRELOAD DEBUG: ⚠️  El contenido no parece ser HTML válido")
            raise DirectDownloadLinkException("El contenido recibido no es HTML válido")
        
        # --- Detección de medidas anti-bot ---
        anti_bot_indicators = [
            "cloudflare", "cf-ray", "challenge", "captcha", "bot detection", 
            "please enable javascript", "browser check", "ddos protection",
            "__cf_bm", "cf_clearance", "turnstile", "hcaptcha", "recaptcha"
        ]
        
        html_lower = html_content.lower()
        detected_protections = [indicator for indicator in anti_bot_indicators if indicator in html_lower]
        
        if detected_protections:
            print(f"FIRELOAD DEBUG: ⚠️  Protecciones anti-bot detectadas: {detected_protections}")
            
            # Verificar específicamente Cloudflare
            if "cloudflare" in html_lower or "cf-ray" in html_lower:
                print("FIRELOAD DEBUG: 🛡️  Cloudflare detectado - cloudscraper debería manejarlo")
                # Esperar un poco más para que cloudscraper procese
                time.sleep(2)
            
            # Verificar CAPTCHA
            if any(cap in html_lower for cap in ["captcha", "hcaptcha", "recaptcha", "turnstile"]):
                print("FIRELOAD DEBUG: 🚫 CAPTCHA detectado - Se requiere intervención manual")
                raise DirectDownloadLinkException(
                    "CAPTCHA detectado. No se puede procesar automáticamente."
                )
        
        # --- Detección de dependencias JavaScript ---
        js_indicators = [
            "document.write", "window.location", "setTimeout", "setInterval",
            "eval(", "document.getElementById", "createElement", "appendChild"
        ]
        
        js_dependencies = [indicator for indicator in js_indicators if indicator in html_content]
        
        if js_dependencies:
            print(f"FIRELOAD DEBUG: ⚠️  JavaScript detectado: {js_dependencies[:3]}...")  # Solo mostrar primeros 3
        
        # Verificar si el contenido parece ser cargado dinámicamente
        if len(html_content.strip()) < 1000:
            print("FIRELOAD DEBUG: ⚠️  Contenido HTML muy pequeño - posible carga dinámica con JS")
        
        # Verificar patrones específicos que indican necesidad de JS
        if "loading..." in html_lower or "please wait" in html_lower:
            print("FIRELOAD DEBUG: ⚠️  Página muestra mensaje de carga - requiere JavaScript")
        
        # Verificar scripts de inicialización
        if "DOMContentLoaded" in html_content or "window.onload" in html_content:
            print("FIRELOAD DEBUG: ℹ️  Scripts de inicialización detectados")
            time.sleep(1)  # Dar tiempo extra
        
        # Debug: Mostrar parte del HTML para verificar contenido
        if "window.Fl" in html_content:
            print("FIRELOAD DEBUG: ✅ Encontrado 'window.Fl' en el HTML")
        else:
            print("FIRELOAD DEBUG: ❌ NO se encontró 'window.Fl' en el HTML")
            
            # Verificar si el contenido está siendo cargado por JavaScript
            if "<script" in html_content and len([s for s in html_content.split("<script") if "Fl" in s]) > 0:
                print("FIRELOAD DEBUG: 🔍 'Fl' encontrado en scripts - podría requerir ejecución JS")
            
            # Buscar patrones alternativos
            if "Fl=" in html_content:
                print("FIRELOAD DEBUG: ✅ Encontrado patrón alternativo 'Fl='")
            elif "dlink" in html_content:
                print("FIRELOAD DEBUG: ✅ Encontrado 'dlink' en el HTML")
            else:
                print("FIRELOAD DEBUG: ❌ No se encontraron patrones conocidos")
                
                # Verificar si necesitamos JavaScript
                if any(indicator in html_content for indicator in [
                    "noscript", "Please enable JavaScript", "JavaScript is required",
                    "document.createElement", "dynamically loaded"
                ]):
                    print("FIRELOAD DEBUG: 🚨 JAVASCRIPT REQUERIDO - El contenido se carga dinámicamente")
                    raise DirectDownloadLinkException(
                        "El sitio requiere JavaScript para cargar el contenido. "
                        "Considera usar Selenium o un navegador automatizado."
                    )

        # --- Paso 2: Extraer datos del objeto window.Fl ---
        print("FIRELOAD DEBUG: Buscando el objeto window.Fl en el HTML...")
        
        # Intentar múltiples patrones de regex
        patterns = [
            r'(?s)window\.Fl\s*=\s*({.*?});',  # Patrón original
            r'(?s)var\s+Fl\s*=\s*({.*?});',    # Patrón alternativo 1
            r'(?s)Fl\s*=\s*({.*?});',          # Patrón alternativo 2
            r'(?s)window\[\"Fl\"\]\s*=\s*({.*?});'  # Patrón alternativo 3
        ]
        
        json_data = None
        for i, pattern in enumerate(patterns):
            match_obj = search(pattern, html_content)
            if match_obj:
                print(f"FIRELOAD DEBUG: Patrón {i+1} encontró coincidencia")
                try:
                    json_data = loads(match_obj.group(1))
                    break
                except Exception as json_error:
                    print(f"FIRELOAD DEBUG: Error parseando JSON con patrón {i+1}: {json_error}")
                    continue
        
        if not json_data:
            # Debug adicional: mostrar parte del HTML donde debería estar
            start_pos = html_content.find("Fl")
            if start_pos != -1:
                sample = html_content[max(0, start_pos-100):start_pos+200]
                print(f"FIRELOAD DEBUG: Contexto donde se encontró 'Fl': {sample}")
            
            # Análisis adicional si no se encuentra el patrón
            print("FIRELOAD DEBUG: 🔍 Analizando posibles causas del fallo...")
            
            # Verificar si hay contenido mínimo
            if len(html_content) < 500:
                print("FIRELOAD DEBUG: ⚠️  HTML muy corto - posible redirección o error")
            
            # Verificar si hay JavaScript que genere el contenido
            script_count = html_content.count("<script")
            print(f"FIRELOAD DEBUG: Encontrados {script_count} tags <script>")
            
            if script_count > 5:
                print("FIRELOAD DEBUG: 🚨 Muchos scripts detectados - contenido probablemente generado por JS")
                
                # Sugerir alternativa con selenium
                selenium_suggestion = """
                SUGERENCIA: Considera usar Selenium para este sitio:
                
                from selenium import webdriver
                from selenium.webdriver.common.by import By
                from selenium.webdriver.support.ui import WebDriverWait
                from selenium.webdriver.support import expected_conditions as EC
                
                driver = webdriver.Chrome()  # o Firefox()
                driver.get(url)
                
                # Esperar a que se cargue el objeto Fl
                wait = WebDriverWait(driver, 10)
                driver.execute_script("return window.Fl")
                """
                print(f"FIRELOAD DEBUG: {selenium_suggestion}")
            
            raise DirectDownloadLinkException(
                "No se pudo encontrar o parsear el bloque de script 'window.Fl' en la página. "
                "El sitio podría requerir JavaScript o tener protecciones anti-bot activas."
            )
        
        print(f"FIRELOAD DEBUG: Datos JSON extraídos: {json_data}")
        
        # Buscar el enlace intermedio
        intermediate_link = json_data.get("dlink") or json_data.get("link") or json_data.get("url")
        
        if not intermediate_link:
            # Mostrar las claves disponibles para debug
            available_keys = list(json_data.keys())
            print(f"FIRELOAD DEBUG: Claves disponibles en JSON: {available_keys}")
            raise DirectDownloadLinkException(
                f"No se encontró enlace intermedio en los datos. Claves disponibles: {available_keys}"
            )

        print(f"FIRELOAD DEBUG: Enlace intermedio encontrado: {intermediate_link}")
        
        # Validar que el enlace intermedio sea una URL válida
        if not intermediate_link.startswith(('http://', 'https://')):
            # Si es una URL relativa, convertirla a absoluta
            intermediate_link = urljoin(url, intermediate_link)
            print(f"FIRELOAD DEBUG: URL convertida a absoluta: {intermediate_link}")

        # --- Paso 3: Seguir el enlace intermedio ---
        print("FIRELOAD DEBUG: Siguiendo enlace intermedio...")
        
        # Simular comportamiento humano con pausa
        time.sleep(1)
        
        final_response = session.get(intermediate_link, timeout=30, allow_redirects=True)

        if final_response.status_code != 200:
            print(f"FIRELOAD DEBUG: ❌ Error en enlace intermedio: {final_response.status_code}")
            
            # Verificar si es un problema de anti-bot en el segundo paso
            if final_response.status_code == 403:
                print("FIRELOAD DEBUG: 🚫 Error 403 - Posible bloqueo anti-bot")
            elif final_response.status_code == 429:
                print("FIRELOAD DEBUG: 🚫 Error 429 - Rate limiting detectado")
                print("FIRELOAD DEBUG: 💡 Sugerencia: Añadir delays más largos entre requests")
            
            raise DirectDownloadLinkException(
                f"El enlace intermedio de Fireload falló. Código: {final_response.status_code}"
            )

        # La URL final después de redirecciones
        direct_link = final_response.url
        print(f"FIRELOAD DEBUG: ✅ Enlace directo obtenido: {direct_link}")
        
        # Validar que el enlace directo sea válido
        if not direct_link or direct_link == intermediate_link:
            print("FIRELOAD DEBUG: ❌ El enlace directo no es válido o no cambió")
            
            # Verificar si la respuesta final contiene indicadores de problemas
            final_content = final_response.text.lower()
            
            if "access denied" in final_content:
                raise DirectDownloadLinkException("Acceso denegado al enlace final")
            elif "rate limit" in final_content:
                raise DirectDownloadLinkException("Rate limit alcanzado")
            elif len(final_content) < 100:
                raise DirectDownloadLinkException("Respuesta final muy corta - posible error")
            
            raise DirectDownloadLinkException("No se pudo obtener un enlace directo válido")
        
        # Verificar que el enlace directo sea de descarga (no otra página de Fireload)
        if "fireload.com" in direct_link:
            print("FIRELOAD DEBUG: ⚠️  El enlace directo aún contiene fireload.com - posible problema")
        
        return direct_link

    except DirectDownloadLinkException:
        raise
    except Exception as e:
        print(f"FIRELOAD DEBUG: Error inesperado: {type(e).__name__} - {str(e)}")
        raise DirectDownloadLinkException(
            f"Error inesperado procesando Fireload: {type(e).__name__} - {str(e)}"
        )
    finally:
        # Cerrar la sesión si existe
        if 'session' in locals():
            try:
                session.close()
            except:
                pass


def get_captcha_token(session, params):
    recaptcha_api = "https://www.google.com/recaptcha/api2"
    res = session.get(f"{recaptcha_api}/anchor", params=params)
    anchor_html = HTML(res.text)
    if not (anchor_token := anchor_html.xpath('//input[@id="recaptcha-token"]/@value')):
        return None
    params["c"] = anchor_token[0]
    params["reason"] = "q"
    res = session.post(f"{recaptcha_api}/reload", params=params)
    if token := findall(r'"rresp","(.*?)"', res.text):
        return token[0]


def buzzheavier(url):
    """
    Generate a direct download link for buzzheavier / bzzhr URLs.
    """
    pattern = r"^https?://(?:buzzheavier\.com|bzzhr\.(?:co|to))/[a-zA-Z0-9]+$"
    if not match(pattern, url):
        return url
    host = f"https://{urlparse(url).netloc}"

    def _bhscraper(session, target_url, folder=False):
        if "/download" not in target_url:
            target_url += "/download"
        target_url = target_url.strip()
        headers = {
            "referer": target_url.split("/download")[0],
            "hx-current-url": target_url.split("/download")[0],
            "hx-request": "true",
            "priority": "u=1, i",
        }
        try:
            response = session.get(target_url, headers=headers, allow_redirects=False)
            d_url = (
                response.headers.get("Hx-Redirect")
                or response.headers.get("location")
                or ""
            ).strip()
            if not d_url:
                if not folder:
                    raise DirectDownloadLinkException("ERROR: No download link found")
                return None
            return d_url
        except DirectDownloadLinkException:
            raise
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {str(e)}") from e

    with create_scraper() as session:
        tree = HTML(session.get(url).text)
        if link := tree.xpath("//a[contains(@hx-get, 'download')]/@hx-get"):
            return _bhscraper(session, f"{host}{link[0].strip()}")
        elif folders := tree.xpath("//tbody[@id='tbody']/tr"):
            details = {"contents": [], "title": "", "total_size": 0}
            for data in folders:
                try:
                    filename = data.xpath(".//a")[0].text.strip()
                    _id = data.xpath(".//a")[0].attrib.get("href", "").strip()
                    size = data.xpath(".//td[@class='text-center']/text()")[0].strip()
                    item_url = _bhscraper(session, f"{host}{_id}", True)
                    if not item_url:
                        continue
                    details["contents"].append(
                        {"path": "", "filename": filename, "url": item_url}
                    )
                    details["total_size"] += speed_string_to_bytes(size)
                except Exception:
                    continue
            if titles := tree.xpath("//span/text()"):
                details["title"] = titles[0].strip()
            if not details["contents"]:
                raise DirectDownloadLinkException("ERROR: No download link found")
            return details
        else:
            raise DirectDownloadLinkException("ERROR: No download link found")


def fuckingfast_dl(url):
    """
    Generate a direct download link for fuckingfast.co URLs.
    @param url: URL from fuckingfast.co
    @return: Direct download link
    """
    url = url.strip()

    try:
        response = get(url)
        content = response.text
        pattern = r'window\.open\((["\'])(https://fuckingfast\.co/dl/[^"\']+)\1'
        match = search(pattern, content)

        if not match:
            raise DirectDownloadLinkException(
                "ERROR: Could not find download link in page"
            )

        direct_url = match.group(2)
        return direct_url

    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {str(e)}") from e


def lulacloud(url):
    """
    Generate a direct download link for www.lulacloud.com URLs.
    @param url: URL from www.lulacloud.com
    @return: Direct download link
    """
    try:
        res = post(url, headers={"Referer": url}, allow_redirects=False)
        return res.headers["location"]
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {str(e)}") from e


def devuploads(url):
    """
    Generate a direct download link for devuploads.com URLs.
    @param url: URL from devuploads.com
    @return: Direct download link
    """
    with Session() as session:
        res = session.get(url)
        html = HTML(res.text)
        if not html.xpath("//input[@name]"):
            raise DirectDownloadLinkException("ERROR: Unable to find link data")
        data = {i.get("name"): i.get("value") for i in html.xpath("//input[@name]")}
        res = session.post("https://gujjukhabar.in/", data=data)
        html = HTML(res.text)
        if not html.xpath("//input[@name]"):
            raise DirectDownloadLinkException("ERROR: Unable to find link data")
        data = {i.get("name"): i.get("value") for i in html.xpath("//input[@name]")}
        resp = session.get(
            "https://du2.devuploads.com/dlhash.php",
            headers={
                "Origin": "https://gujjukhabar.in",
                "Referer": "https://gujjukhabar.in/",
            },
        )
        if not resp.text:
            raise DirectDownloadLinkException("ERROR: Unable to find ipp value")
        data["ipp"] = resp.text.strip()
        if not data.get("rand"):
            raise DirectDownloadLinkException("ERROR: Unable to find rand value")
        randpost = session.post(
            "https://devuploads.com/token/token.php",
            data={"rand": data["rand"], "msg": ""},
            headers={
                "Origin": "https://gujjukhabar.in",
                "Referer": "https://gujjukhabar.in/",
            },
        )
        if not randpost:
            raise DirectDownloadLinkException("ERROR: Unable to find xd value")
        data["xd"] = randpost.text.strip()
        res = session.post(url, data=data)
        html = HTML(res.text)
        if not html.xpath("//input[@name='orilink']/@value"):
            raise DirectDownloadLinkException("ERROR: Unable to find Direct Link")
        direct_link = html.xpath("//input[@name='orilink']/@value")
        return direct_link[0]

def uploadhaven(url):
    """
    Generate a direct download link for uploadhaven.com URLs.
    @param url: URL from uploadhaven.com
    @return: Direct download link
    """
    try:
        res = get(url,headers={'Referer':'http://steamunlocked.net/'})
        html = HTML(res.text)
        if not html.xpath('//form[@method="POST"]//input'):
            raise DirectDownloadLinkException("ERROR: Unable to find link data")        
        data = {i.get("name"): i.get("value") for i in html.xpath('//form[@method="POST"]//input')}
        sleep(15)
        res = post(url, data=data, headers={'Referer': url}, cookies=res.cookies)
        html = HTML(res.text)
        if not html.xpath('//div[@class="alert alert-success mb-0"]//a'):
            raise DirectDownloadLinkException("ERROR: Unable to find link data")
        a = html.xpath('//div[@class="alert alert-success mb-0"]//a')[0]
        return a.get('href')
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {str(e)}") from e

def mediafile(url):
    """
    Generate a direct download link for mediafile.cc URLs.
    @param url: URL from mediafile.cc
    @return: Direct download link
    """
    try:
        res = get(url, allow_redirects=True)
        match = search(r"href='([^']+)'", res.text)
        if not match:
            raise DirectDownloadLinkException("ERROR: Unable to find link data")        
        download_url = match.group(1)
        sleep(60)
        res = get(download_url, headers={'Referer': url}, cookies=res.cookies)
        postvalue = search(r'showFileInformation(.*);', res.text)
        if not postvalue:
            raise DirectDownloadLinkException("ERROR: Unable to find post value")       
        postid = postvalue.group(1).replace('(','').replace(')','')
        response = post('https://mediafile.cc/account/ajax/file_details',data={"u": postid}, headers={"X-Requested-With": "XMLHttpRequest"})
        html = response.json()['html']
        return [i for i in findall(r'https://[^\s"\']+', html) if 'download_token' in i][1]
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {str(e)}") from e

def _extract_mediafire_from_html(html):
    """Extrae (direct_url, filename) desde un árbol lxml de una página de MediaFire."""
    filename = ""
    if fn := html.xpath('//div[@class="dl-info"]//div[@class="filename"]/text()'):
        filename = fn[0].strip()
    elif fn := html.xpath('//div[@class="dl-btn-label"]/@title'):
        filename = fn[0].strip()

    for btn in html.xpath('//a[@id="downloadButton" or @aria-label="Download file"]'):
        scrambled = btn.attrib.get("data-scrambled-url", "").strip()
        if scrambled:
            try:
                pad = "=" * (-len(scrambled) % 4)
                decoded = b64decode(scrambled + pad).decode("utf-8", errors="ignore").strip()
                if decoded.startswith(("http://", "https://", "//")):
                    return decoded, filename
            except Exception:
                pass
        href = btn.attrib.get("href", "").strip()
        if href and href != "#" and not href.startswith("javascript:"):
            return href, filename
    return None, filename


def mediafire(url, session=None):
    if "/folder/" in url:
        return mediafireFolder(url)
    if "::" in url:
        _password = url.split("::")[-1]
        url = url.split("::")[-2]
    else:
        _password = ""
    if final_link := findall(
        r"https?:\/\/download\d+\.mediafire\.com\/\S+\/\S+\/\S+", url
    ):
        return final_link[0]

    def _repair_download(url, session):
        try:
            html = HTML(session.get(url).text)
            if new_link := html.xpath('//a[@id="continue-btn"]/@href'):
                return mediafire(f"https://mediafire.com/{new_link[0]}")
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e

    if session is None:
        session = create_scraper()
        parsed_url = urlparse(url)
        url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"
    try:
        resp = session.get(url)
        if resp.status_code == 403 or (
            "Just a moment..." in resp.text and "action=check" in resp.url
        ):
            session.close()
            raise DirectDownloadLinkException(
                "ERROR: MediaFire solicitó verificación anti-bot (Cloudflare HTTP 403). Ábrelo directamente en tu navegador."
            )
        html = HTML(resp.text)
    except DirectDownloadLinkException:
        raise
    except Exception as e:
        session.close()
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if error := html.xpath('//p[@class="notranslate"]/text()'):
        session.close()
        raise DirectDownloadLinkException(f"ERROR: {error[0]}")
    if html.xpath("//div[@class='passwordPrompt']"):
        if not _password:
            session.close()
            raise DirectDownloadLinkException(
                f"ERROR: {PASSWORD_ERROR_MESSAGE}".format(url)
            )
        try:
            html = HTML(session.post(url, data={"downloadp": _password}).text)
        except Exception as e:
            session.close()
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if html.xpath("//div[@class='passwordPrompt']"):
            session.close()
            raise DirectDownloadLinkException("ERROR: Wrong password.")
    direct_url, filename = _extract_mediafire_from_html(html)
    if not direct_url:
        if repair_link := html.xpath("//a[@class='retry']/@href"):
            return _repair_download(repair_link[0], session)
        session.close()
        raise DirectDownloadLinkException(
            "ERROR: No links found in this page Try Again"
        )
    if direct_url.startswith("//"):
        final_url = f"https://{direct_url[2:]}"
        if _password:
            final_url += f"::{_password}"
        return mediafire(final_url, session)
    session.close()
    if filename:
        return {"url": direct_url, "filename": filename}
    return direct_url


def osdn(url):
    with create_scraper() as session:
        try:
            html = HTML(session.get(url).text)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if not (direct_link := html.xapth('//a[@class="mirror_link"]/@href')):
            raise DirectDownloadLinkException("ERROR: Direct link not found")
        return f"https://osdn.net{direct_link[0]}"


def yandex_disk(url: str) -> str:
    """Yandex.Disk direct link generator
    Based on https://github.com/wldhx/yadisk-direct"""
    try:
        link = findall(r"\b(https?://(yadi\.sk|disk\.yandex\.(com|ru))\S+)", url)[0][0]
    except IndexError:
        return "No Yandex.Disk links found\n"
    api = "https://cloud-api.yandex.net/v1/disk/public/resources/download?public_key={}"
    try:
        return get(api.format(link)).json()["href"]
    except KeyError as e:
        raise DirectDownloadLinkException(
            "ERROR: File not found/Download limit reached"
        ) from e


def github(url):
    """GitHub direct links generator"""
    try:
        findall(r"\bhttps?://.*github\.com.*releases\S+", url)[0]
    except IndexError as e:
        raise DirectDownloadLinkException("No GitHub Releases links found") from e
    with create_scraper() as session:
        _res = session.get(url, stream=True, allow_redirects=False)
        if "location" in _res.headers:
            return _res.headers["location"]
        raise DirectDownloadLinkException("ERROR: Can't extract the link")


def hxfile(url):
    if not ospath.isfile("hxfile.txt"):
        raise DirectDownloadLinkException("ERROR: hxfile.txt (cookies) Not Found!")
    try:
        jar = MozillaCookieJar()
        jar.load("hxfile.txt")
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    cookies = {cookie.name: cookie.value for cookie in jar}
    try:
        if url.strip().endswith(".html"):
            url = url[:-5]
        file_code = url.split("/")[-1]
        html = HTML(
            post(
                url,
                data={"op": "download2", "id": file_code},
                cookies=cookies,
            ).text
        )
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if direct_link := html.xpath("//a[@class='btn btn-dow']/@href"):
        header = [f"Referer: {url}"]
        return direct_link[0], header
    raise DirectDownloadLinkException("ERROR: Direct download link not found")


def onedrive(link):
    """Onedrive direct link generator
    By https://github.com/junedkh"""
    with create_scraper() as session:
        try:
            link = session.get(link).url
            parsed_link = urlparse(link)
            link_data = parse_qs(parsed_link.query)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if not link_data:
            raise DirectDownloadLinkException("ERROR: Unable to find link_data")
        folder_id = link_data.get("resid")
        if not folder_id:
            raise DirectDownloadLinkException("ERROR: folder id not found")
        folder_id = folder_id[0]
        authkey = link_data.get("authkey")
        if not authkey:
            raise DirectDownloadLinkException("ERROR: authkey not found")
        authkey = authkey[0]
        boundary = uuid4()
        headers = {"content-type": f"multipart/form-data;boundary={boundary}"}
        data = f"--{boundary}\r\nContent-Disposition: form-data;name=data\r\nPrefer: Migration=EnableRedirect;FailOnMigratedFiles\r\nX-HTTP-Method-Override: GET\r\nContent-Type: application/json\r\n\r\n--{boundary}--"
        try:
            resp = session.get(
                f'https://api.onedrive.com/v1.0/drives/{folder_id.split("!", 1)[0]}/items/{folder_id}?$select=id,@content.downloadUrl&ump=1&authKey={authkey}',
                headers=headers,
                data=data,
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if "@content.downloadUrl" not in resp:
        raise DirectDownloadLinkException("ERROR: Direct link not found")
    return resp["@content.downloadUrl"]


def pixeldrain(url):
    try:
        url = url.rstrip("/")
        code = url.split("/")[-1].split("?", 1)[0]
        try:
            response = get("https://cdn.pixeldrain.eu.cc/", allow_redirects=True, timeout=10)
            if response.status_code < 400 and response.url:
                return response.url.rstrip("/") + "/" + code
        except Exception:
            pass
        return f"https://pixeldrain.com/api/file/{code}?download"
    except Exception as e:
        raise DirectDownloadLinkException("ERROR: Direct link not found") from e


def streamtape(url):
    splitted_url = url.split("/")
    _id = splitted_url[4] if len(splitted_url) >= 6 else splitted_url[-1]
    try:
        html = HTML(get(url).text)
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    script = html.xpath(
        "//script[contains(text(),'ideoooolink')]/text()"
    ) or html.xpath("//script[contains(text(),'ideoolink')]/text()")
    if not script:
        raise DirectDownloadLinkException("ERROR: requeries script not found")
    if not (link := findall(r"(&expires\S+)'", script[0])):
        raise DirectDownloadLinkException("ERROR: Download link not found")
    return f"https://streamtape.com/get_video?id={_id}{link[-1]}"


def racaty(url):
    with create_scraper() as session:
        try:
            url = session.get(url).url
            json_data = {"op": "download2", "id": url.split("/")[-1]}
            html = HTML(session.post(url, data=json_data).text)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if direct_link := html.xpath("//a[@id='uniqueExpirylink']/@href"):
        return direct_link[0]
    else:
        raise DirectDownloadLinkException("ERROR: Direct link not found")


def fichier(link):
    """1Fichier direct link generator
    Based on https://github.com/Maujar
    """
    regex = r"^([http:\/\/|https:\/\/]+)?.*1fichier\.com\/\?.+"
    gan = match(regex, link)
    if not gan:
        raise DirectDownloadLinkException("ERROR: The link you entered is wrong!")
    if "::" in link:
        pswd = link.split("::")[-1]
        url = link.split("::")[-2]
    else:
        pswd = None
        url = link
    cget = create_scraper().request
    try:
        if pswd is None:
            req = cget("post", url)
        else:
            pw = {"pass": pswd}
            req = cget("post", url, data=pw)
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if req.status_code == 404:
        raise DirectDownloadLinkException(
            "ERROR: File not found/The link you entered is wrong!"
        )
    html = HTML(req.text)
    if dl_url := html.xpath('//a[@class="ok btn-general btn-orange"]/@href'):
        return dl_url[0]
    if not (ct_warn := html.xpath('//div[@class="ct_warn"]')):
        raise DirectDownloadLinkException(
            "ERROR: Error trying to generate Direct Link from 1fichier!"
        )
    if len(ct_warn) == 3:
        str_2 = ct_warn[-1].text
        if "you must wait" in str_2.lower():
            if numbers := [int(word) for word in str_2.split() if word.isdigit()]:
                raise DirectDownloadLinkException(
                    f"ERROR: 1fichier is on a limit. Please wait {numbers[0]} minute."
                )
            else:
                raise DirectDownloadLinkException(
                    "ERROR: 1fichier is on a limit. Please wait a few minutes/hour."
                )
        elif "protect access" in str_2.lower():
            raise DirectDownloadLinkException(
                f"ERROR:\n{PASSWORD_ERROR_MESSAGE.format(link)}"
            )
        else:
            raise DirectDownloadLinkException(
                "ERROR: Failed to generate Direct Link from 1fichier!"
            )
    elif len(ct_warn) == 4:
        str_1 = ct_warn[-2].text
        str_3 = ct_warn[-1].text
        if "you must wait" in str_1.lower():
            if numbers := [int(word) for word in str_1.split() if word.isdigit()]:
                raise DirectDownloadLinkException(
                    f"ERROR: 1fichier is on a limit. Please wait {numbers[0]} minute."
                )
            else:
                raise DirectDownloadLinkException(
                    "ERROR: 1fichier is on a limit. Please wait a few minutes/hour."
                )
        elif "bad password" in str_3.lower():
            raise DirectDownloadLinkException(
                "ERROR: The password you entered is wrong!"
            )
    raise DirectDownloadLinkException(
        "ERROR: Error trying to generate Direct Link from 1fichier!"
    )


def solidfiles(url):
    """Solidfiles direct link generator
    Based on https://github.com/Xonshiz/SolidFiles-Downloader
    By https://github.com/Jusidama18"""
    with create_scraper() as session:
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_9_4) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/36.0.1985.125 Safari/537.36"
            }
            pageSource = session.get(url, headers=headers).text
            mainOptions = str(
                search(r"viewerOptions\'\,\ (.*?)\)\;", pageSource).group(1)
            )
            return loads(mainOptions)["downloadUrl"]
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e


def krakenfiles(url):
    with Session() as session:
        try:
            _res = session.get(url)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        html = HTML(_res.text)
        if post_url := html.xpath('//form[@id="dl-form"]/@action'):
            post_url = f"https://krakenfiles.com{post_url[0]}"
        else:
            raise DirectDownloadLinkException("ERROR: Unable to find post link.")
        if token := html.xpath('//input[@id="dl-token"]/@value'):
            data = {"token": token[0]}
        else:
            raise DirectDownloadLinkException("ERROR: Unable to find token for post.")
        try:
            _json = session.post(post_url, data=data).json()
        except Exception as e:
            raise DirectDownloadLinkException(
                f"ERROR: {e.__class__.__name__} While send post request"
            ) from e
    if _json["status"] != "ok":
        raise DirectDownloadLinkException(
            "ERROR: Unable to find download after post request"
        )
    return _json["url"]


def uploadee(url):
    with create_scraper() as session:
        try:
            html = HTML(session.get(url).text)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if link := html.xpath("//a[@id='d_l']/@href"):
        return link[0]
    else:
        raise DirectDownloadLinkException("ERROR: Direct Link not found")


def terabox(url):
    """Extrae enlaces de descarga directa desde TeraBox usando su API nativa.
    Requiere la variable de entorno TERABOX_NDUS (o TERABOX_COOKIE) para generar dlink rápido.
    """
    if "/file/" in url:
        return url

    ndus = (environ.get("TERABOX_NDUS") or environ.get("TERABOX_COOKIE") or "").strip()
    if ndus.startswith("ndus="):
        ndus = ndus[5:]

    tb_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
    }

    with Session() as session:
        session.headers.update(tb_headers)
        if ndus:
            session.cookies.set("ndus", ndus, domain=".1024tera.com")
            session.cookies.set("ndus", ndus, domain=".terabox.app")
            session.cookies.set("ndus", ndus, domain=".terabox.com")

        try:
            page_resp = session.get(url, timeout=20, allow_redirects=True)
            page_resp.raise_for_status()
        except Exception as e:
            raise DirectDownloadLinkException(
                f"ERROR: No se pudo conectar con TeraBox ({e.__class__.__name__})"
            ) from e

        parsed = urlparse(page_resp.url)
        domain = parsed.netloc or "www.1024tera.com"
        surl = parse_qs(parsed.query).get("surl", [""])[0]
        if not surl and "/s/" in urlparse(url).path:
            surl = urlparse(url).path.split("/s/")[1].split("/")[0].split("?")[0]
            if surl.startswith("1"):
                surl = surl[1:]

        if not surl:
            raise DirectDownloadLinkException("ERROR: Enlace de TeraBox inválido (sin surl).")

        m_js = search(r'fn%28%22([A-F0-9]+)%22%29', page_resp.text) or search(
            r'"jsToken"\s*:\s*"([A-F0-9]+)"', page_resp.text
        )
        if not m_js:
            raise DirectDownloadLinkException(
                "ERROR: TeraBox no devolvió jsToken (enlace inválido o verificación requerida)."
            )
        js_token = m_js.group(1)

        api_host = "dm.terabox.app" if ndus else domain
        list_headers = {
            "Referer": f"https://{api_host}/sharing/link?surl={surl}",
            "X-Requested-With": "XMLHttpRequest",
            "Origin": f"https://{api_host}",
        }
        if ndus:
            list_headers["Cookie"] = f"ndus={ndus}"

        def _fetch_list(dir_path=""):
            params = {
                "app_id": "250528",
                "web": "1",
                "channel": "dubox",
                "clienttype": "0",
                "jsToken": js_token,
                "shorturl": surl,
                "root": "0" if dir_path else "1",
            }
            if dir_path:
                params["dir"] = dir_path
            try:
                r = session.get(
                    f"https://{api_host}/share/list",
                    params=params,
                    headers=list_headers,
                    timeout=20,
                )
                return r.json()
            except Exception as e:
                raise DirectDownloadLinkException(
                    f"ERROR: Fallo al consultar la lista de TeraBox ({e.__class__.__name__})"
                ) from e

        data = _fetch_list()
        if data.get("errno") != 0:
            raise DirectDownloadLinkException(
                f"ERROR: TeraBox devolvió error {data.get('errno')} ({data.get('errmsg', 'desconocido')})."
            )

        raw_files = data.get("list") or []
        if not raw_files:
            raise DirectDownloadLinkException("ERROR: No se encontraron archivos en este enlace de TeraBox.")

        # Si es una carpeta raíz única, expandir su contenido
        if len(raw_files) == 1 and str(raw_files[0].get("isdir")) == "1":
            sub = _fetch_list(raw_files[0].get("path", ""))
            if sub.get("errno") == 0 and sub.get("list"):
                raw_files = sub["list"]

        def _resolve_fast_cdn(dlink):
            if not dlink:
                return ""
            try:
                h = session.head(
                    dlink,
                    headers=list_headers,
                    allow_redirects=False,
                    timeout=15,
                )
                loc = h.headers.get("Location")
                if loc and loc.startswith("http"):
                    return loc
            except Exception:
                pass
            return dlink

        details = {"contents": [], "title": "", "total_size": 0, "header": ""}
        for item in raw_files:
            if str(item.get("isdir")) == "1":
                continue
            fname = item.get("server_filename") or "archivo_terabox"
            dlink = _resolve_fast_cdn(item.get("dlink", ""))
            size = int(item.get("size") or 0)
            details["total_size"] += size
            details["contents"].append(
                {
                    "path": item.get("path", ""),
                    "filename": fname,
                    "url": dlink,
                }
            )

        if not details["contents"]:
            raise DirectDownloadLinkException("ERROR: No hay archivos descargables en este enlace de TeraBox.")

        if not any(c["url"] for c in details["contents"]):
            first_name = details["contents"][0]["filename"]
            raise DirectDownloadLinkException(
                f"ERROR: Archivo encontrado ({first_name}), pero TeraBox requiere configurar la variable de entorno TERABOX_NDUS (cookie 'ndus' de una cuenta de TeraBox) para generar enlaces directos rápidos."
            )

        details["title"] = details["contents"][0]["filename"]
        if len(details["contents"]) == 1:
            return {
                "url": details["contents"][0]["url"],
                "filename": details["contents"][0]["filename"],
            }
        return details


def filepress(url):
    with create_scraper() as session:
        try:
            url = session.get(url).url
            raw = urlparse(url)
            json_data = {
                "id": raw.path.split("/")[-1],
                "method": "publicDownlaod",
            }
            api = f"{raw.scheme}://{raw.hostname}/api/file/downlaod/"
            res2 = session.post(
                api,
                headers={"Referer": f"{raw.scheme}://{raw.hostname}"},
                json=json_data,
            ).json()
            json_data2 = {
                "id": res2["data"],
                "method": "publicUserDownlaod",
            }
            api2 = "https://new2.filepress.store/api/file/downlaod2/"
            res = session.post(
                api2,
                headers={"Referer": f"{raw.scheme}://{raw.hostname}"},
                json=json_data2,
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if "data" not in res:
        raise DirectDownloadLinkException(f'ERROR: {res["statusText"]}')
    return f'https://drive.google.com/uc?id={res["data"]}&export=download'


def gdtot(url):
    cget = create_scraper().request
    try:
        res = cget("GET", f'https://gdtot.pro/file/{url.split("/")[-1]}')
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    token_url = HTML(res.text).xpath(
        "//a[contains(@class,'inline-flex items-center justify-center')]/@href"
    )
    if not token_url:
        try:
            url = cget("GET", url).url
            p_url = urlparse(url)
            res = cget(
                "GET", f"{p_url.scheme}://{p_url.hostname}/ddl/{url.split('/')[-1]}"
            )
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if (
            drive_link := findall(r"myDl\('(.*?)'\)", res.text)
        ) and "drive.google.com" in drive_link[0]:
            return drive_link[0]
        else:
            raise DirectDownloadLinkException(
                "ERROR: Drive Link not found, Try in your broswer"
            )
    token_url = token_url[0]
    try:
        token_page = cget("GET", token_url)
    except Exception as e:
        raise DirectDownloadLinkException(
            f"ERROR: {e.__class__.__name__} with {token_url}"
        ) from e
    path = findall(r'\("(.*?)"\)', token_page.text)
    if not path:
        raise DirectDownloadLinkException("ERROR: Cannot bypass this")
    path = path[0]
    raw = urlparse(token_url)
    final_url = f"{raw.scheme}://{raw.hostname}{path}"
    return sharer_scraper(final_url)


def sharer_scraper(url):
    cget = create_scraper().request
    try:
        url = cget("GET", url).url
        raw = urlparse(url)
        header = {
            "useragent": "Mozilla/5.0 (Windows; U; Windows NT 5.1; en-US) AppleWebKit/534.10 (KHTML, like Gecko) Chrome/7.0.548.0 Safari/534.10"
        }
        res = cget("GET", url, headers=header)
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    key = findall(r'"key",\s+"(.*?)"', res.text)
    if not key:
        raise DirectDownloadLinkException("ERROR: Key not found!")
    key = key[0]
    if not HTML(res.text).xpath("//button[@id='drc']"):
        raise DirectDownloadLinkException(
            "ERROR: This link don't have direct download button"
        )
    boundary = uuid4()
    headers = {
        "Content-Type": f"multipart/form-data; boundary=----WebKitFormBoundary{boundary}",
        "x-token": raw.hostname,
        "useragent": "Mozilla/5.0 (Windows; U; Windows NT 5.1; en-US) AppleWebKit/534.10 (KHTML, like Gecko) Chrome/7.0.548.0 Safari/534.10",
    }

    data = (
        f'------WebKitFormBoundary{boundary}\r\nContent-Disposition: form-data; name="action"\r\n\r\ndirect\r\n'
        f'------WebKitFormBoundary{boundary}\r\nContent-Disposition: form-data; name="key"\r\n\r\n{key}\r\n'
        f'------WebKitFormBoundary{boundary}\r\nContent-Disposition: form-data; name="action_token"\r\n\r\n\r\n'
        f"------WebKitFormBoundary{boundary}--\r\n"
    )
    try:
        res = cget("POST", url, cookies=res.cookies, headers=headers, data=data).json()
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if "url" not in res:
        raise DirectDownloadLinkException(
            "ERROR: Drive Link not found, Try in your broswer"
        )
    if "drive.google.com" in res["url"] or "drive.usercontent.google.com" in res["url"]:
        return res["url"]
    try:
        res = cget("GET", res["url"])
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if (drive_link := HTML(res.text).xpath("//a[contains(@class,'btn')]/@href")) and (
        "drive.google.com" in drive_link[0]
        or "drive.usercontent.google.com" in drive_link[0]
    ):
        return drive_link[0]
    else:
        raise DirectDownloadLinkException(
            "ERROR: Drive Link not found, Try in your broswer"
        )


def wetransfer(url):
    with create_scraper() as session:
        try:
            url = session.get(url).url
            splited_url = url.split("/")
            json_data = {"security_hash": splited_url[-1], "intent": "entire_transfer"}
            res = session.post(
                f"https://wetransfer.com/api/v4/transfers/{splited_url[-2]}/download",
                json=json_data,
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if "direct_link" in res:
        return res["direct_link"]
    elif "message" in res:
        raise DirectDownloadLinkException(f"ERROR: {res['message']}")
    elif "error" in res:
        raise DirectDownloadLinkException(f"ERROR: {res['error']}")
    else:
        raise DirectDownloadLinkException("ERROR: cannot find direct link")


def akmfiles(url):
    with create_scraper() as session:
        try:
            html = HTML(
                session.post(
                    url,
                    data={"op": "download2", "id": url.split("/")[-1]},
                ).text
            )
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if direct_link := html.xpath("//a[contains(@class,'btn btn-dow')]/@href"):
        return direct_link[0]
    else:
        raise DirectDownloadLinkException("ERROR: Direct link not found")


def shrdsk(url):
    with create_scraper() as session:
        try:
            _json = session.get(
                f'https://us-central1-affiliate2apk.cloudfunctions.net/get_data?shortid={url.split("/")[-1]}',
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if "download_data" not in _json:
            raise DirectDownloadLinkException("ERROR: Download data not found")
        try:
            _res = session.get(
                f"https://shrdsk.me/download/{_json['download_data']}",
                allow_redirects=False,
            )
            if "Location" in _res.headers:
                return _res.headers["Location"]
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    raise DirectDownloadLinkException("ERROR: cannot find direct link in headers")


def linkBox(url: str):
    parsed_url = urlparse(url)
    try:
        shareToken = parsed_url.path.split("/")[-1]
    except:
        raise DirectDownloadLinkException("ERROR: invalid URL")

    details = {"contents": [], "title": "", "total_size": 0}

    def __singleItem(session, itemId):
        try:
            _json = session.get(
                "https://www.linkbox.to/api/file/detail",
                params={"itemId": itemId},
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        data = _json["data"]
        if not data:
            if "msg" in _json:
                raise DirectDownloadLinkException(f"ERROR: {_json['msg']}")
            raise DirectDownloadLinkException("ERROR: data not found")
        itemInfo = data["itemInfo"]
        if not itemInfo:
            raise DirectDownloadLinkException("ERROR: itemInfo not found")
        filename = itemInfo["name"]
        sub_type = itemInfo.get("sub_type")
        if sub_type and not filename.strip().endswith(sub_type):
            filename += f".{sub_type}"
        if not details["title"]:
            details["title"] = filename
        item = {
            "path": "",
            "filename": filename,
            "url": itemInfo["url"],
        }
        if "size" in itemInfo:
            size = itemInfo["size"]
            if isinstance(size, str) and size.isdigit():
                size = float(size)
            details["total_size"] += size
        details["contents"].append(item)

    def __fetch_links(session, _id=0, folderPath=""):
        params = {
            "shareToken": shareToken,
            "pageSize": 1000,
            "pid": _id,
        }
        try:
            _json = session.get(
                "https://www.linkbox.to/api/file/share_out_list",
                params=params,
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        data = _json["data"]
        if not data:
            if "msg" in _json:
                raise DirectDownloadLinkException(f"ERROR: {_json['msg']}")
            raise DirectDownloadLinkException("ERROR: data not found")
        try:
            if data["shareType"] == "singleItem":
                return __singleItem(session, data["itemId"])
        except:
            pass
        if not details["title"]:
            details["title"] = data["dirName"]
        contents = data["list"]
        if not contents:
            return None
        for content in contents:
            if content["type"] == "dir" and "url" not in content:
                if not folderPath:
                    newFolderPath = ospath.join(details["title"], content["name"])
                else:
                    newFolderPath = ospath.join(folderPath, content["name"])
                if not details["title"]:
                    details["title"] = content["name"]
                __fetch_links(session, content["id"], newFolderPath)
            elif "url" in content:
                if not folderPath:
                    folderPath = details["title"]
                filename = content["name"]
                if (
                    sub_type := content.get("sub_type")
                ) and not filename.strip().endswith(sub_type):
                    filename += f".{sub_type}"
                item = {
                    "path": ospath.join(folderPath),
                    "filename": filename,
                    "url": content["url"],
                }
                if "size" in content:
                    size = content["size"]
                    if isinstance(size, str) and size.isdigit():
                        size = float(size)
                    details["total_size"] += size
                details["contents"].append(item)

    try:
        with Session() as session:
            __fetch_links(session)
    except DirectDownloadLinkException as e:
        raise e
    return details


@lru_cache(1)
def _gofile_salt(_slot):
    try:
        js = get("https://gofile.io/js/wt.obf.js", timeout=15).text
        js = sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), js)
        if salt := search(r"'([0-9a-f]{14})'", js[js.index("generateWT") :]):
            return salt[1]
    except Exception:
        pass
    return "12af056dacea0b"


def gofile(url):
    try:
        if "::" in url:
            _password = url.split("::")[-1]
            _password = sha256(_password.encode("utf-8")).hexdigest()
            url = url.split("::")[-2]
        else:
            _password = ""
        _id = url.rstrip("/").split("/")[-1]
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}")

    def __add_content_item(node, folderPath, details):
        if not folderPath:
            folderPath = details["title"]
        item = {
            "path": ospath.join(folderPath),
            "filename": node["name"],
            "url": node["link"],
        }
        if "size" in node:
            size = node["size"]
            if isinstance(size, str) and size.isdigit():
                size = float(size)
            details["total_size"] += size
        details["contents"].append(item)
        return folderPath

    def __get_token(session):
        headers = {
            "User-Agent": user_agent,
            "Accept-Encoding": "gzip, deflate, br",
            "Accept": "*/*",
            "Connection": "keep-alive",
        }
        __url = "https://api.gofile.io/accounts"
        try:
            __res = session.post(__url, headers=headers, timeout=15).json()
            if __res["status"] != "ok":
                raise DirectDownloadLinkException("ERROR: Failed to get token.")
            return __res["data"]["token"]
        except Exception as e:
            raise e

    def __fetch_links(session, _id, folderPath=""):
        _url = f"https://api.gofile.io/contents/{_id}?cache=true"
        time_slot = int(time()) // 14400
        raw = f"{user_agent}::en-US::{token}::{time_slot}::{_gofile_salt(time_slot)}"
        wt = sha256(raw.encode()).hexdigest()
        headers = {
            "User-Agent": user_agent,
            "Accept-Encoding": "gzip, deflate, br",
            "Accept": "*/*",
            "Connection": "keep-alive",
            "Authorization": f"Bearer {token}",
            "X-Website-Token": wt,
            "X-BL": "en-US",
        }
        if _password:
            _url += f"&password={_password}"
        try:
            _json = session.get(_url, headers=headers, timeout=15).json()
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}")
        if _json["status"] in "error-passwordRequired":
            raise DirectDownloadLinkException(
                f"ERROR:\n{PASSWORD_ERROR_MESSAGE.format(url)}"
            )
        if _json["status"] in "error-passwordWrong":
            raise DirectDownloadLinkException("ERROR: This password is wrong !")
        if _json["status"] in "error-notFound":
            raise DirectDownloadLinkException(
                "ERROR: File not found on gofile's server"
            )
        if _json["status"] in "error-notPublic":
            raise DirectDownloadLinkException("ERROR: This folder is not public")

        data = _json["data"]

        if not details["title"]:
            details["title"] = data["name"] if data["type"] == "folder" else _id

        if "children" not in data:
            __add_content_item(data, folderPath, details)
            return

        for content in data["children"].values():
            if content["type"] == "folder":
                if not content.get("public", True):
                    continue
                base = folderPath if folderPath else details["title"]
                newFolderPath = ospath.join(base, content["name"])
                __fetch_links(session, content["id"], newFolderPath)
            else:
                folderPath = __add_content_item(content, folderPath, details)

    details = {"contents": [], "title": "", "total_size": 0}
    with Session() as session:
        try:
            token = __get_token(session)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}")
        details["header"] = [f"Cookie: accountToken={token}"]
        try:
            __fetch_links(session, _id)
        except Exception as e:
            raise DirectDownloadLinkException(e)

    if len(details["contents"]) == 1:
        return {
            "url": details["contents"][0]["url"],
            "filename": details["contents"][0]["filename"],
            "header": details["header"],
        }
    return details


def mediafireFolder(url):
    if "::" in url:
        _password = url.split("::")[-1]
        url = url.split("::")[-2]
    else:
        _password = ""
    try:
        raw = url.split("/", 4)[-1]
        folderkey = raw.split("/", 1)[0]
        folderkey = folderkey.split(",")
    except:
        raise DirectDownloadLinkException("ERROR: Could not parse ")
    if len(folderkey) == 1:
        folderkey = folderkey[0]
    details = {"contents": [], "title": "", "total_size": 0, "header": ""}

    session = create_scraper()
    adapter = HTTPAdapter(
        max_retries=Retry(total=10, read=10, connect=10, backoff_factor=0.3)
    )
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session = create_scraper(
        browser={"browser": "firefox", "platform": "windows", "mobile": False},
        delay=10,
        sess=session,
    )
    folder_infos = []

    def __get_info(folderkey):
        try:
            if isinstance(folderkey, list):
                folderkey = ",".join(folderkey)
            _json = session.post(
                "https://www.mediafire.com/api/1.5/folder/get_info.php",
                data={
                    "recursive": "yes",
                    "folder_key": folderkey,
                    "response_format": "json",
                },
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(
                f"ERROR: {e.__class__.__name__} While getting info"
            )
        _res = _json["response"]
        if "folder_infos" in _res:
            folder_infos.extend(_res["folder_infos"])
        elif "folder_info" in _res:
            folder_infos.append(_res["folder_info"])
        elif "message" in _res:
            raise DirectDownloadLinkException(f"ERROR: {_res['message']}")
        else:
            raise DirectDownloadLinkException("ERROR: something went wrong!")

    try:
        __get_info(folderkey)
    except Exception as e:
        raise DirectDownloadLinkException(e)

    details["title"] = folder_infos[0]["name"]

    def __scraper(url):
        session = create_scraper()
        parsed_url = urlparse(url)
        url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"

        def __repair_download(url):
            try:
                html = HTML(session.get(url).text)
                if new_link := html.xpath('//a[@id="continue-btn"]/@href'):
                    return __scraper(f"https://mediafire.com/{new_link[0]}")
            except:
                return None

        try:
            html = HTML(session.get(url).text)
        except:
            return None
        if html.xpath("//div[@class='passwordPrompt']"):
            if not _password:
                raise DirectDownloadLinkException(
                    f"ERROR: {PASSWORD_ERROR_MESSAGE}".format(url)
                )
            try:
                html = HTML(session.post(url, data={"downloadp": _password}).text)
            except:
                return None
            if html.xpath("//div[@class='passwordPrompt']"):
                return None
        direct_url, _ = _extract_mediafire_from_html(html)
        if direct_url:
            if direct_url.startswith("//"):
                return __scraper(f"https:{direct_url}")
            return direct_url
        if repair_link := html.xpath("//a[@class='retry']/@href"):
            return __repair_download(repair_link[0])

    def __get_content(folderKey, folderPath="", content_type="folders"):
        try:
            params = {
                "content_type": content_type,
                "folder_key": folderKey,
                "response_format": "json",
            }
            _json = session.get(
                "https://www.mediafire.com/api/1.5/folder/get_content.php",
                params=params,
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(
                f"ERROR: {e.__class__.__name__} While getting content"
            )
        _res = _json["response"]
        if "message" in _res:
            raise DirectDownloadLinkException(f"ERROR: {_res['message']}")
        _folder_content = _res["folder_content"]
        if content_type == "folders":
            folders = _folder_content["folders"]
            for folder in folders:
                if folderPath:
                    newFolderPath = ospath.join(folderPath, folder["name"])
                else:
                    newFolderPath = ospath.join(folder["name"])
                __get_content(folder["folderkey"], newFolderPath)
            __get_content(folderKey, folderPath, "files")
        else:
            files = _folder_content["files"]
            for file in files:
                item = {}
                if not (_url := __scraper(file["links"]["normal_download"])):
                    continue
                item["filename"] = file["filename"]
                if not folderPath:
                    folderPath = details["title"]
                item["path"] = ospath.join(folderPath)
                item["url"] = _url
                if "size" in file:
                    size = file["size"]
                    if isinstance(size, str) and size.isdigit():
                        size = float(size)
                    details["total_size"] += size
                details["contents"].append(item)

    try:
        for folder in folder_infos:
            __get_content(folder["folderkey"], folder["name"])
    except Exception as e:
        raise DirectDownloadLinkException(e)
    finally:
        session.close()
    if len(details["contents"]) == 1:
        return (details["contents"][0]["url"], [details["header"]])
    return details


def cf_bypass(url):
    "DO NOT ABUSE THIS"
    try:
        data = {"cmd": "request.get", "url": url, "maxTimeout": 60000}
        _json = post(
            "https://cf.jmdkh.eu.org/v1",
            headers={"Content-Type": "application/json"},
            json=data,
        ).json()
        if _json["status"] == "ok":
            return _json["solution"]["response"]
    except Exception as e:
        e
    raise DirectDownloadLinkException("ERROR: Con't bypass cloudflare")


def send_cm_file(url, file_id=None):
    if "::" in url:
        _password = url.split("::")[-1]
        url = url.split("::")[-2]
    else:
        _password = ""
    _passwordNeed = False
    with create_scraper() as session:
        if file_id is None:
            try:
                html = HTML(session.get(url).text)
            except Exception as e:
                raise DirectDownloadLinkException(
                    f"ERROR: {e.__class__.__name__}"
                ) from e
            if html.xpath("//input[@name='password']"):
                _passwordNeed = True
            if not (file_id := html.xpath("//input[@name='id']/@value")):
                raise DirectDownloadLinkException("ERROR: file_id not found")
        try:
            data = {"op": "download2", "id": file_id}
            if _password and _passwordNeed:
                data["password"] = _password
            _res = session.post("https://send.cm/", data=data, allow_redirects=False)
            if "Location" in _res.headers:
                return (_res.headers["Location"], ["Referer: https://send.cm/"])
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if _passwordNeed:
            raise DirectDownloadLinkException(
                f"ERROR:\n{PASSWORD_ERROR_MESSAGE.format(url)}"
            )
        raise DirectDownloadLinkException("ERROR: Direct link not found")


def send_cm(url):
    if "/d/" in url:
        return send_cm_file(url)
    elif "/s/" not in url:
        file_id = url.split("/")[-1]
        return send_cm_file(url, file_id)
    splitted_url = url.split("/")
    details = {
        "contents": [],
        "title": "",
        "total_size": 0,
        "header": "Referer: https://send.cm/",
    }
    if len(splitted_url) == 5:
        url += "/"
        splitted_url = url.split("/")
    if len(splitted_url) >= 7:
        details["title"] = splitted_url[5]
    else:
        details["title"] = splitted_url[-1]
    session = Session()

    def __collectFolders(html):
        folders = []
        folders_urls = html.xpath("//h6/a/@href")
        folders_names = html.xpath("//h6/a/text()")
        for folders_url, folders_name in zip(folders_urls, folders_names):
            folders.append(
                {
                    "folder_link": folders_url.strip(),
                    "folder_name": folders_name.strip(),
                }
            )
        return folders

    def __getFile_link(file_id):
        try:
            _res = session.post(
                "https://send.cm/",
                data={"op": "download2", "id": file_id},
                allow_redirects=False,
            )
            if "Location" in _res.headers:
                return _res.headers["Location"]
        except:
            pass

    def __getFiles(html):
        files = []
        hrefs = html.xpath('//tr[@class="selectable"]//a/@href')
        file_names = html.xpath('//tr[@class="selectable"]//a/text()')
        sizes = html.xpath('//tr[@class="selectable"]//span/text()')
        for href, file_name, size_text in zip(hrefs, file_names, sizes):
            files.append(
                {
                    "file_id": href.split("/")[-1],
                    "file_name": file_name.strip(),
                    "size": speed_string_to_bytes(size_text.strip()),
                }
            )
        return files

    def __writeContents(html_text, folderPath=""):
        folders = __collectFolders(html_text)
        for folder in folders:
            _html = HTML(cf_bypass(folder["folder_link"]))
            __writeContents(_html, ospath.join(folderPath, folder["folder_name"]))
        files = __getFiles(html_text)
        for file in files:
            if not (link := __getFile_link(file["file_id"])):
                continue
            item = {"url": link, "filename": file["filename"], "path": folderPath}
            details["total_size"] += file["size"]
            details["contents"].append(item)

    try:
        mainHtml = HTML(cf_bypass(url))
    except DirectDownloadLinkException as e:
        raise e
    except Exception as e:
        raise DirectDownloadLinkException(
            f"ERROR: {e.__class__.__name__} While getting mainHtml"
        )

    try:
        __writeContents(mainHtml, details["title"])
    except DirectDownloadLinkException as e:
        raise e
    except Exception as e:
        raise DirectDownloadLinkException(
            f"ERROR: {e.__class__.__name__} While writing Contents"
        )
    finally:
        session.close()
    if len(details["contents"]) == 1:
        return (details["contents"][0]["url"], [details["header"]])
    return details


def doods(url):
    if "/e/" in url:
        url = url.replace("/e/", "/d/")
    parsed_url = urlparse(url)
    with create_scraper() as session:
        try:
            html = HTML(session.get(url).text)
        except Exception as e:
            raise DirectDownloadLinkException(
                f"ERROR: {e.__class__.__name__} While fetching token link"
            ) from e
        if not (link := html.xpath("//div[@class='download-content']//a/@href")):
            raise DirectDownloadLinkException(
                "ERROR: Token Link not found or maybe not allow to download! open in browser."
            )
        link = f"{parsed_url.scheme}://{parsed_url.hostname}{link[0]}"
        sleep(2)
        try:
            _res = session.get(link)
        except Exception as e:
            raise DirectDownloadLinkException(
                f"ERROR: {e.__class__.__name__} While fetching download link"
            ) from e
    if not (link := search(r"window\.open\('(\S+)'", _res.text)):
        raise DirectDownloadLinkException("ERROR: Download link not found try again")
    return (link.group(1), [f"Referer: {parsed_url.scheme}://{parsed_url.hostname}/"])


def easyupload(url):
    if "::" in url:
        _password = url.split("::")[-1]
        url = url.split("::")[-2]
    else:
        _password = ""
    file_id = url.split("/")[-1]
    with create_scraper() as session:
        try:
            _res = session.get(url)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}")
        first_page_html = HTML(_res.text)
        if (
            first_page_html.xpath("//h6[contains(text(),'Password Protected')]")
            and not _password
        ):
            raise DirectDownloadLinkException(
                f"ERROR:\n{PASSWORD_ERROR_MESSAGE.format(url)}"
            )
        if not (
            match := search(
                r"https://eu(?:[1-9][0-9]?|100)\.easyupload\.io/action\.php", _res.text
            )
        ):
            raise DirectDownloadLinkException(
                "ERROR: Failed to get server for EasyUpload Link"
            )
        action_url = match.group()
        session.headers.update({"referer": "https://easyupload.io/"})
        recaptcha_params = {
            "k": "6LfWajMdAAAAAGLXz_nxz2tHnuqa-abQqC97DIZ3",
            "ar": "1",
            "co": "aHR0cHM6Ly9lYXN5dXBsb2FkLmlvOjQ0Mw..",
            "hl": "en",
            "v": "0hCdE87LyjzAkFO5Ff-v7Hj1",
            "size": "invisible",
            "cb": "c3o1vbaxbmwe",
        }
        if not (captcha_token := get_captcha_token(session, recaptcha_params)):
            raise DirectDownloadLinkException("ERROR: Captcha token not found")
        try:
            data = {
                "type": "download-token",
                "url": file_id,
                "value": _password,
                "captchatoken": captcha_token,
                "method": "regular",
            }
            json_resp = session.post(url=action_url, data=data).json()
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if "download_link" in json_resp:
        return json_resp["download_link"]
    elif "data" in json_resp:
        raise DirectDownloadLinkException(
            f"ERROR: Failed to generate direct link due to {json_resp['data']}"
        )
    raise DirectDownloadLinkException(
        "ERROR: Failed to generate direct link from EasyUpload."
    )


def filelions_and_streamwish(url):
    parsed_url = urlparse(url)
    hostname = parsed_url.hostname
    scheme = parsed_url.scheme
    if any(
        x in hostname
        for x in [
            "filelions.co",
            "filelions.live",
            "filelions.to",
            "filelions.site",
            "cabecabean.lol",
            "filelions.online",
            "mycloudz.cc",
        ]
    ):
        apiKey = Config.FILELION_API
        apiUrl = "https://vidhideapi.com"
    elif any(
        x in hostname
        for x in [
            "embedwish.com",
            "kissmovies.net",
            "kitabmarkaz.xyz",
            "wishfast.top",
            "streamwish.to",
        ]
    ):
        apiKey = Config.STREAMWISH_API
        apiUrl = "https://api.streamwish.com"
    if not apiKey:
        raise DirectDownloadLinkException(
            f"ERROR: API is not provided get it from {scheme}://{hostname}"
        )
    file_code = url.split("/")[-1]
    quality = ""
    if bool(file_code.strip().endswith(("_o", "_h", "_n", "_l"))):
        spited_file_code = file_code.rsplit("_", 1)
        quality = spited_file_code[1]
        file_code = spited_file_code[0]
    url = f"{scheme}://{hostname}/{file_code}"
    try:
        _res = get(
            f"{apiUrl}/api/file/direct_link",
            params={"key": apiKey, "file_code": file_code, "hls": "1"},
        ).json()
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if _res["status"] != 200:
        raise DirectDownloadLinkException(f"ERROR: {_res['msg']}")
    result = _res["result"]
    if not result["versions"]:
        raise DirectDownloadLinkException("ERROR: File Not Found")
    error = "\nProvide a quality to download the video\nAvailable Quality:"
    for version in result["versions"]:
        if quality == version["name"]:
            return version["url"]
        elif version["name"] == "l":
            error += "\nLow"
        elif version["name"] == "n":
            error += "\nNormal"
        elif version["name"] == "o":
            error += "\nOriginal"
        elif version["name"] == "h":
            error += "\nHD"
        error += f" <code>{url}_{version['name']}</code>"
    raise DirectDownloadLinkException(f"ERROR: {error}")


def streamvid(url: str):
    file_code = url.split("/")[-1]
    parsed_url = urlparse(url)
    url = f"{parsed_url.scheme}://{parsed_url.hostname}/d/{file_code}"
    quality_defined = bool(url.strip().endswith(("_o", "_h", "_n", "_l")))
    with create_scraper() as session:
        try:
            html = HTML(session.get(url).text)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if quality_defined:
            data = {}
            if not (inputs := html.xpath('//form[@id="F1"]//input')):
                raise DirectDownloadLinkException("ERROR: No inputs found")
            for i in inputs:
                if key := i.get("name"):
                    data[key] = i.get("value")
            try:
                html = HTML(session.post(url, data=data).text)
            except Exception as e:
                raise DirectDownloadLinkException(
                    f"ERROR: {e.__class__.__name__}"
                ) from e
            if not (
                script := html.xpath(
                    '//script[contains(text(),"document.location.href")]/text()'
                )
            ):
                if error := html.xpath(
                    '//div[@class="alert alert-danger"][1]/text()[2]'
                ):
                    raise DirectDownloadLinkException(f"ERROR: {error[0]}")
                raise DirectDownloadLinkException(
                    "ERROR: direct link script not found!"
                )
            if directLink := findall(r'document\.location\.href="(.*)"', script[0]):
                return directLink[0]
            raise DirectDownloadLinkException(
                "ERROR: direct link not found! in the script"
            )
        elif (qualities_urls := html.xpath('//div[@id="dl_versions"]/a/@href')) and (
            qualities := html.xpath('//div[@id="dl_versions"]/a/text()[2]')
        ):
            error = "\nProvide a quality to download the video\nAvailable Quality:"
            for quality_url, quality in zip(qualities_urls, qualities):
                error += f"\n{quality.strip()} <code>{quality_url}</code>"
            raise DirectDownloadLinkException(f"ERROR: {error}")
        elif error := html.xpath('//div[@class="not-found-text"]/text()'):
            raise DirectDownloadLinkException(f"ERROR: {error[0]}")
        raise DirectDownloadLinkException("ERROR: Something went wrong")


def streamhub(url):
    file_code = url.split("/")[-1]
    parsed_url = urlparse(url)
    url = f"{parsed_url.scheme}://{parsed_url.hostname}/d/{file_code}"
    with create_scraper() as session:
        try:
            html = HTML(session.get(url).text)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if not (inputs := html.xpath('//form[@name="F1"]//input')):
            raise DirectDownloadLinkException("ERROR: No inputs found")
        data = {}
        for i in inputs:
            if key := i.get("name"):
                data[key] = i.get("value")
        session.headers.update({"referer": url})
        sleep(1)
        try:
            html = HTML(session.post(url, data=data).text)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if directLink := html.xpath(
            '//a[@class="btn btn-primary btn-go downloadbtn"]/@href'
        ):
            return directLink[0]
        if error := html.xpath('//div[@class="alert alert-danger"]/text()[2]'):
            raise DirectDownloadLinkException(f"ERROR: {error[0]}")
        raise DirectDownloadLinkException("ERROR: direct link not found!")


def pcloud(url):
    with create_scraper() as session:
        try:
            res = session.get(url)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if link := findall(r".downloadlink.:..(https:.*)..", res.text):
        return link[0].replace(r"\/", "/")
    raise DirectDownloadLinkException("ERROR: Direct link not found")


def tmpsend(url):
    parsed_url = urlparse(url)
    if any(x in parsed_url.path for x in ["thank-you", "download"]):
        query_params = parse_qs(parsed_url.query)
        if file_id := query_params.get("d"):
            file_id = file_id[0]
    elif not (file_id := parsed_url.path.strip("/")):
        raise DirectDownloadLinkException("ERROR: Invalid URL format")
    referer_url = f"https://tmpsend.com/thank-you?d={file_id}"
    header = [f"Referer: {referer_url}"]
    download_link = f"https://tmpsend.com/download?d={file_id}"
    return download_link, header


def qiwi(url):
    """qiwi.gg link generator
    based on https://github.com/aenulrofik"""
    file_id = url.split("/")[-1]
    try:
        res = get(url).text
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    tree = HTML(res)
    if name := tree.xpath('//h1[@class="page_TextHeading__VsM7r"]/text()'):
        ext = name[0].split(".")[-1]
        return f"https://spyderrock.com/{file_id}.{ext}"
    else:
        raise DirectDownloadLinkException("ERROR: File not found")


def mp4upload(url):
    with Session() as session:
        try:
            url = url.replace("embed-", "")
            req = session.get(url).text
            tree = HTML(req)
            inputs = tree.xpath("//input")
            header = ["Referer: https://www.mp4upload.com/"]
            data = {input.get("name"): input.get("value") for input in inputs}
            if not data:
                raise DirectDownloadLinkException("ERROR: File Not Found!")
            post = session.post(
                url,
                data=data,
                headers={
                    "User-Agent": user_agent,
                    "Referer": "https://www.mp4upload.com/",
                },
            ).text
            tree = HTML(post)
            inputs = tree.xpath('//form[@name="F1"]//input')
            data = {
                input.get("name"): input.get("value").replace(" ", "")
                for input in inputs
            }
            if not data:
                raise DirectDownloadLinkException("ERROR: File Not Found!")
            data["referer"] = url
            direct_link = session.post(url, data=data).url
            return direct_link, header
        except:
            raise DirectDownloadLinkException("ERROR: File Not Found!")


def berkasdrive(url):
    """berkasdrive.com link generator
    by https://github.com/aenulrofik"""
    try:
        sesi = get(url).text
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    html = HTML(sesi)
    if link := html.xpath("//script")[0].text.split('"')[1]:
        return b64decode(link).decode("utf-8")
    else:
        raise DirectDownloadLinkException("ERROR: File Not Found!")


def swisstransfer(link):
    matched_link = match(
        r"https://www\.swisstransfer\.com/d/([\w-]+)(?:\:\:(\w+))?", link
    )
    if not matched_link:
        raise DirectDownloadLinkException(
            f"ERROR: Invalid SwissTransfer link format {link}"
        )

    transfer_id, password = matched_link.groups()
    password = password or ""

    def encode_password(password):
        return b64encode(password.encode("utf-8")).decode("utf-8") if password else ""

    def getfile(transfer_id, password):
        url = f"https://www.swisstransfer.com/api/links/{transfer_id}"
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Authorization": encode_password(password) if password else "",
            "Content-Type": "" if password else "application/json",
        }
        response = get(url, headers=headers)

        if response.status_code == 200:
            try:
                return response.json(), [f"{k}: {v}" for k, v in headers.items() if v]
            except ValueError:
                raise DirectDownloadLinkException(
                    f"ERROR: Error parsing JSON response {response.text}"
                )
        raise DirectDownloadLinkException(
            f"ERROR: Error fetching file details {response.status_code}, {response.text}"
        )

    def gettoken(password, containerUUID, fileUUID):
        url = "https://www.swisstransfer.com/api/generateDownloadToken"
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Content-Type": "application/json",
        }
        body = {
            "password": password,
            "containerUUID": containerUUID,
            "fileUUID": fileUUID,
        }

        response = post(url, headers=headers, json=body)

        if response.status_code == 200:
            return response.text.strip().replace('"', "")
        raise DirectDownloadLinkException(
            f"ERROR: Error generating download token {response.status_code}, {response.text}"
        )

    data, _ = getfile(transfer_id, password)
    if not data:
        return None

    try:
        container_uuid = data["data"]["containerUUID"]
        download_host = data["data"]["downloadHost"]
        files = data["data"]["container"]["files"]
        folder_name = data["data"]["container"]["message"] or "unknown"
    except (KeyError, IndexError, TypeError) as e:
        raise DirectDownloadLinkException(f"ERROR: Error parsing file details {e}")

    total_size = sum(file["fileSizeInBytes"] for file in files)

    if len(files) == 1:
        file = files[0]
        file_uuid = file["UUID"]
        token = gettoken(password, container_uuid, file_uuid)
        download_url = f"https://{download_host}/api/download/{transfer_id}/{file_uuid}?token={token}"
        return download_url, ["User-Agent:Mozilla/5.0"]

    contents = []
    for file in files:
        file_uuid = file["UUID"]
        file_name = file["fileName"]
        file_size = file["fileSizeInBytes"]

        token = gettoken(password, container_uuid, file_uuid)
        if not token:
            continue

        download_url = f"https://{download_host}/api/download/{transfer_id}/{file_uuid}?token={token}"
        contents.append({"filename": file_name, "path": "", "url": download_url})

    return {
        "contents": contents,
        "title": folder_name,
        "total_size": total_size,
        "header": "User-Agent:Mozilla/5.0",
    }

# ... y así sucesivamente para TODAS las funciones.

# ===============================================================
def transferit(url):
    """Extrae enlaces de descarga directa (plaintext) de Transfer.it."""
    if "::" in url:
        _password = url.split("::")[-1]
        url = url.split("::")[-2]
    else:
        _password = ""

    m = search(r"transfer\.it/t/([A-Za-z0-9_-]+)", url)
    if not m:
        raise DirectDownloadLinkException("ERROR: Enlace de Transfer.it inválido.")
    xh = m.group(1)

    api_base = "https://g.api.mega.co.nz/cs"
    headers = {
        "User-Agent": user_agent,
        "Referer": "https://transfer.it/",
        "Origin": "https://transfer.it",
        "Content-Type": "text/plain;charset=UTF-8",
    }

    def _b64url_decode(val):
        if not val or not isinstance(val, str):
            return ""
        pad = "=" * (-len(val) % 4)
        try:
            return b64decode(val.replace("-", "+").replace("_", "/") + pad).decode(
                "utf-8", errors="replace"
            )
        except Exception:
            return ""

    def _mega_error_msg(code):
        errors = {
            -2: "Argumento inválido en la solicitud a Transfer.it.",
            -9: "Transferencia no encontrada o expirada.",
            -11: "Acceso denegado (puede requerir contraseña).",
            -16: "Transferencia bloqueada o no disponible.",
            -18: "Transfer.it temporalmente no disponible, intenta de nuevo.",
        }
        return errors.get(code, f"Transfer.it devolvió código de error {code}.")

    with Session() as session:
        session.headers.update(headers)
        req_id = 1

        def _cs_call(payload, extra_params=None):
            nonlocal req_id
            params = {"id": req_id, "v": 3, "domain": "transferit", "bc": 1}
            if extra_params:
                params.update(extra_params)
            req_id += 1
            try:
                resp = session.post(api_base, params=params, json=payload, timeout=20)
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                raise DirectDownloadLinkException(
                    f"ERROR: Fallo al contactar Transfer.it ({e.__class__.__name__})"
                ) from e
            if isinstance(data, int):
                raise DirectDownloadLinkException(f"ERROR: {_mega_error_msg(data)}")
            if not isinstance(data, list) or not data:
                raise DirectDownloadLinkException("ERROR: Respuesta vacía de Transfer.it.")
            first = data[0]
            if isinstance(first, int):
                raise DirectDownloadLinkException(f"ERROR: {_mega_error_msg(first)}")
            return first

        # 1. Obtener metadatos de la transferencia (título / tamaño)
        xi_req = {"a": "xi", "xh": xh}
        if _password:
            xi_req["pw"] = _password
        info = _cs_call([xi_req])
        title = _b64url_decode(info.get("t", "")) or xh

        # 2. Listar nodos de la transferencia
        x_params = {"x": xh}
        if _password:
            x_params["pw"] = _password
        tree = _cs_call([{"a": "f", "c": 1, "r": 1}], extra_params=x_params)
        nodes = tree.get("f", [])
        file_nodes = [n for n in nodes if n.get("t") == 0 and n.get("h")]
        if not file_nodes:
            raise DirectDownloadLinkException(
                "ERROR: No se encontraron archivos descargables en esta transferencia."
            )

        def _get_direct_url(node_handle, filename):
            res = _cs_call(
                [{"a": "g", "n": node_handle, "pt": 1, "g": 1, "ssl": 2}],
                extra_params=x_params,
            )
            dl_url = res.get("g")
            if not isinstance(dl_url, str) or not dl_url.startswith("http"):
                err = res.get("e")
                if isinstance(err, int):
                    raise DirectDownloadLinkException(f"ERROR: {_mega_error_msg(err)}")
                raise DirectDownloadLinkException(
                    "ERROR: No se pudo obtener el enlace directo de Transfer.it."
                )
            if filename:
                dl_url = f"{dl_url}/{quote(filename)}"
            return dl_url

        if len(file_nodes) == 1:
            node = file_nodes[0]
            direct_url = _get_direct_url(node["h"], title)
            return {"url": direct_url, "filename": title}

        details = {"contents": [], "title": title, "total_size": 0, "header": ""}
        for idx, node in enumerate(file_nodes, start=1):
            fname = f"{title}_{idx}" if title else node["h"]
            direct_url = _get_direct_url(node["h"], fname)
            size = node.get("s", 0) or 0
            details["total_size"] += size
            details["contents"].append(
                {
                    "filename": fname,
                    "path": title,
                    "url": direct_url,
                }
            )
        return details


def sourceforge(url):
    if not url.rstrip("/").endswith("/download"):
        url = f"{url.rstrip('/')}/download"
    with create_scraper() as session:
        res = session.get(url, headers={"Referer": url.rsplit("/", 2)[0] + "/"}, timeout=20)
        meta = [
            x
            for x in HTML(res.text).xpath("//meta[@http-equiv]/@content")
            if "url=http" in x
        ]
        if not meta:
            raise DirectDownloadLinkException("ERROR: File Not Found")
        res = session.get(
            meta[0].split("url=", 1)[1],
            headers={"Referer": url},
            allow_redirects=False,
            timeout=20,
        )
    if not (durl := res.headers.get("location", "")):
        raise DirectDownloadLinkException("ERROR: File Not Found")
    return durl


def _hubcloud_links(session, url):
    try:
        tree = HTML(session.get(url, timeout=20).text)
        if gen := tree.xpath("//a[@id='download']/@href"):
            tree = HTML(session.get(gen[0], timeout=20).text)
        return [
            h
            for h in tree.xpath("//a[contains(@class, 'btn-lg')]/@href")
            if h.startswith("http") and "vdplay" not in h
        ]
    except Exception:
        return []


def _first_alive(session, links):
    fallback = ""
    for durl in links:
        try:
            if "bzzhr.co" in durl or "bzzhr.to" in durl:
                return buzzheavier(durl)
            res = session.head(durl, timeout=15, allow_redirects=True)
            if inner := parse_qs(urlparse(res.url).query).get("link"):
                durl = inner[0]
                res = session.head(durl, timeout=15, allow_redirects=True)
            if res.status_code < 400 and "text/html" not in res.headers.get(
                "content-type", ""
            ):
                return durl
            fallback = fallback or durl
        except Exception:
            continue
    return fallback


def hubcloud(url):
    with create_scraper() as session:
        if durl := _first_alive(session, _hubcloud_links(session, url)):
            return durl
    raise DirectDownloadLinkException("ERROR: File Not Found or Expired")


def hubdrive(url):
    parsed = urlparse(url)
    file_id = parsed.path.rstrip("/").rsplit("/", 1)[-1]
    host = f"{parsed.scheme}://{parsed.netloc}"
    links = []
    with create_scraper() as session:
        tree = HTML(session.get(url, timeout=20).text)
        if "/packs/" in url:
            details = {
                "contents": [],
                "title": (tree.xpath("//title/text()") or [""])[0]
                .split("|")[-1]
                .strip(),
                "total_size": 0,
            }
            for row in tree.xpath("//div[contains(@class, 'pack-clean-file')]"):
                name = row.xpath(".//div[contains(@class, 'pack-clean-title')]/text()")
                size = row.xpath(".//div[contains(@class, 'pack-clean-size')]/text()")
                item = row.xpath(".//a[contains(@class, 'pack-clean-link')]/@href")
                if not name or not item:
                    continue
                details["contents"].append(
                    {
                        "path": "",
                        "filename": name[0].strip(),
                        "url": hubdrive(f"{host}{item[0]}"),
                    }
                )
                details["total_size"] += speed_string_to_bytes(
                    size[0].strip() if size else "0b"
                )
            if not details["contents"]:
                raise DirectDownloadLinkException("ERROR: No files found in pack")
            return details
        try:
            res = session.post(
                f"{host}/ajax.php?ajax=direct-download",
                data={"id": file_id},
                headers={"X-Requested-With": "XMLHttpRequest", "Referer": url},
                timeout=20,
            )
            if gd := res.json().get("data", {}).get("gd"):
                links.append(gd)
        except Exception:
            pass
        if mirror := tree.xpath("//a[contains(@href, 'hubcloud')]/@href"):
            links += _hubcloud_links(session, mirror[0])
        if durl := _first_alive(session, links):
            return durl
    raise DirectDownloadLinkException("ERROR: File Not Found or Expired")


def gdflix(url):
    with create_scraper() as session:
        res = session.get(url, timeout=20)
        tree = HTML(res.text)
        if "/pack/" in url:
            host = f"https://{urlparse(res.url).netloc}"
            details = {
                "contents": [],
                "title": (tree.xpath("//title/text()") or [""])[0]
                .split("|")[-1]
                .strip(),
                "total_size": 0,
            }
            for link in tree.xpath("//a[starts-with(@href, '/file/')]"):
                name, _, size = " ".join(link.itertext()).strip().rpartition("[")
                details["contents"].append(
                    {
                        "path": "",
                        "filename": name.strip(),
                        "url": gdflix(f"{host}{link.attrib['href']}"),
                    }
                )
                details["total_size"] += speed_string_to_bytes(size.strip("] "))
            if not details["contents"]:
                raise DirectDownloadLinkException("ERROR: No files found in pack")
            return details
        if not (instant := tree.xpath("//a[contains(@href, 'instant')]/@href")):
            raise DirectDownloadLinkException("ERROR: Instant DL link not found")
        res = session.get(instant[0], allow_redirects=False, timeout=20)
        if not (loc := res.headers.get("location", "").strip()):
            raise DirectDownloadLinkException("ERROR: File Not Found or Expired")
        if durl := parse_qs(urlparse(loc).query).get("url"):
            return durl[0]
        return loc


def instagram(link: str) -> str:
    api_url = Config.INSTADL_API or "https://instagramcdn.vercel.app"
    full_url = f"{api_url}/api/video?postUrl={quote(link)}"
    try:
        response = get(full_url, timeout=20)
        response.raise_for_status()
        data = response.json()
        if (
            data.get("status") == "success"
            and "data" in data
            and "videoUrl" in data["data"]
        ):
            return data["data"]["videoUrl"]
        raise DirectDownloadLinkException("ERROR: Failed to retrieve video URL.")
    except DirectDownloadLinkException:
        raise
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e}") from e


def debrid_link(url):
    with create_scraper() as session:
        resp = session.post(
            f"https://debrid-link.com/api/v2/downloader/add?access_token={Config.DEBRID_LINK_API}",
            data={"url": url},
            timeout=20,
        ).json()
    if not resp.get("success"):
        raise DirectDownloadLinkException(
            f"ERROR: {resp.get('error')} & ERROR ID: {resp.get('error_id')}"
        )
    if isinstance(resp.get("value"), dict):
        return {
            "url": resp["value"]["downloadUrl"],
            "filename": resp["value"].get("name", ""),
        }
    elif isinstance(resp.get("value"), list):
        details = {
            "contents": [],
            "title": ospath.basename(url.rstrip("/")),
            "total_size": 0,
        }
        for dl in resp["value"]:
            if dl.get("expired", False):
                continue
            details["contents"].append(
                {
                    "path": ospath.join(details["title"]),
                    "filename": dl["name"],
                    "url": dl["downloadUrl"],
                }
            )
            if "size" in dl:
                details["total_size"] += dl["size"]
        return details
    raise DirectDownloadLinkException("ERROR: Unexpected Debrid-Link response")


ALLDEBRID_FRIENDLY_ERRORS = {
    "AUTH_BAD_APIKEY": "ALLDEBRID_API_KEY inválida.",
    "AUTH_BLOCKED": "La cuenta de AllDebrid está bloqueada.",
    "AUTH_USER_BANNED": "La cuenta de AllDebrid está suspendida.",
    "LINK_HOST_NOT_SUPPORTED": "Servidor no soportado por AllDebrid.",
    "LINK_HOST_LIMIT_REACHED": "Límite diario de AllDebrid alcanzado para este servidor.",
    "LINK_HOST_UNAVAILABLE": "Servidor temporalmente no disponible en AllDebrid.",
    "LINK_DOWN": "El archivo ya no está disponible.",
    "LINK_PASS_PROTECTED": "Enlace protegido con contraseña.",
    "LINK_TEMPORARY_UNAVAILABLE": "Enlace temporalmente no disponible.",
    "LINK_NOT_SUPPORTED": "Enlace no soportado por AllDebrid.",
    "MAGNET_INVALID_URI": "Enlace magnet inválido.",
    "MAGNET_TOO_MANY_ACTIVE": "Demasiados magnets activos en AllDebrid.",
}


def _alldebrid_call(session, method, endpoint, params=None, data=None):
    api_key = (Config.ALLDEBRID_API_KEY or "").strip()
    if not api_key:
        raise DirectDownloadLinkException("ERROR: ALLDEBRID_API_KEY no configurada.")
    req_params = {"agent": "nesslink", "apikey": api_key}
    if params:
        req_params.update(params)
    try:
        resp = session.request(method, endpoint, params=req_params, data=data, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
    except Exception as e:
        raise DirectDownloadLinkException(
            f"ERROR: Fallo de red con AllDebrid ({e.__class__.__name__})"
        ) from e
    if not isinstance(payload, dict) or payload.get("status") != "success":
        err = (payload.get("error") or {}) if isinstance(payload, dict) else {}
        code = (err.get("code") or "UNKNOWN").strip()
        msg = ALLDEBRID_FRIENDLY_ERRORS.get(code, err.get("message") or code)
        raise DirectDownloadLinkException(f"ERROR: AllDebrid — {msg}")
    return payload.get("data") or {}


def alldebrid_resolve(link):
    """Desbloquea enlaces de hosters o magnets usando AllDebrid API v4."""
    with Session() as session:
        session.headers.update({"User-Agent": user_agent})

        if link.lower().startswith("magnet:"):
            up = _alldebrid_call(
                session,
                "POST",
                "https://api.alldebrid.com/v4/magnet/upload",
                data=[("magnets[]", link)],
            )
            magnets = up.get("magnets") or []
            if not magnets or "error" in magnets[0]:
                raise DirectDownloadLinkException("ERROR: AllDebrid no pudo procesar el magnet.")
            magnet_id = magnets[0].get("id")
            name = magnets[0].get("name") or "torrent"
            deadline = time() + max(10, Config.ALLDEBRID_TIMEOUT)

            while True:
                st = _alldebrid_call(
                    session,
                    "POST",
                    "https://api.alldebrid.com/v4.1/magnet/status",
                    data=[("id", str(magnet_id))],
                ).get("magnets")
                if isinstance(st, list):
                    st = st[0] if st else {}
                code = int((st or {}).get("statusCode", 0) or 0)
                if code == 4:
                    break
                if code >= 5:
                    raise DirectDownloadLinkException(
                        f"ERROR: AllDebrid magnet falló (código {code})."
                    )
                if time() >= deadline:
                    raise DirectDownloadLinkException(
                        "ERROR: Tiempo de espera agotado esperando a que AllDebrid descargue el magnet."
                    )
                sleep(3)

            files_data = _alldebrid_call(
                session,
                "POST",
                "https://api.alldebrid.com/v4/magnet/files",
                data=[("id[]", str(magnet_id))],
            ).get("magnets") or []
            raw_nodes = (files_data[0].get("files") or []) if files_data else []

            flat = []
            def _walk_ad(nodes, prefix=""):
                for node in nodes:
                    if not isinstance(node, dict):
                        continue
                    if isinstance(node.get("e"), list):
                        _walk_ad(node["e"], f"{prefix}{node.get('n', '')}/")
                    elif node.get("l"):
                        flat.append(
                            {
                                "filename": node.get("n", "archivo"),
                                "path": prefix.strip("/"),
                                "size": int(node.get("s") or 0),
                                "ad_link": node["l"],
                            }
                        )
            _walk_ad(raw_nodes)

            details = {"contents": [], "title": name, "total_size": 0, "header": ""}
            for entry in flat:
                unlocked = _alldebrid_call(
                    session,
                    "POST",
                    "https://api.alldebrid.com/v4/link/unlock",
                    data=[("link", entry["ad_link"])],
                )
                if unlocked.get("link"):
                    details["contents"].append(
                        {
                            "filename": unlocked.get("filename") or entry["filename"],
                            "path": entry["path"],
                            "url": unlocked["link"],
                        }
                    )
                    details["total_size"] += int(unlocked.get("filesize") or entry["size"] or 0)
            if not details["contents"]:
                raise DirectDownloadLinkException("ERROR: AllDebrid no devolvió archivos descargables.")
            if len(details["contents"]) == 1:
                return {
                    "url": details["contents"][0]["url"],
                    "filename": details["contents"][0]["filename"],
                }
            return details

        data = _alldebrid_call(
            session,
            "GET",
            "https://api.alldebrid.com/v4/link/unlock",
            params={"link": link},
        )
        direct = data.get("link")
        filename = data.get("filename") or urlparse(link).path.rstrip("/").rsplit("/", 1)[-1] or "archivo"
        if isinstance(direct, str) and direct:
            return {"url": direct, "filename": filename}

        streams = data.get("streams") or []
        contents = []
        total_size = 0
        for s in streams:
            s_url = s.get("link") or s.get("url")
            if s_url:
                sz = int(s.get("filesize") or 0)
                total_size += sz
                contents.append(
                    {
                        "filename": s.get("filename") or f"{filename} ({s.get('quality', 'stream')})",
                        "path": "",
                        "url": s_url,
                    }
                )
        if contents:
            return {"contents": contents, "title": filename, "total_size": total_size, "header": ""}
        raise DirectDownloadLinkException("ERROR: AllDebrid no devolvió un enlace válido.")


def ytdlp_extract(url):
    """Extractor universal opcional basado en yt-dlp (download=False) para +1000 sitios de video/audio."""
    try:
        from yt_dlp import YoutubeDL
    except ImportError:
        return None

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "extract_flat": False,
        "socket_timeout": 15,
    }
    if Config.YTDLP_COOKIES_FILE and ospath.isfile(Config.YTDLP_COOKIES_FILE):
        opts["cookiefile"] = Config.YTDLP_COOKIES_FILE

    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: yt-dlp no pudo extraer este enlace ({e})") from e

    if not info:
        return None

    def _pick_best_url(entry):
        if entry.get("url") and str(entry["url"]).startswith("http"):
            return entry["url"]
        formats = entry.get("formats") or []
        progressive = [
            f for f in formats
            if f.get("url")
            and str(f["url"]).startswith("http")
            and f.get("vcodec") not in (None, "none")
            and f.get("acodec") not in (None, "none")
        ]
        if progressive:
            progressive.sort(key=lambda f: (f.get("height") or 0, f.get("tbr") or 0), reverse=True)
            return progressive[0]["url"]
        http_fmts = [f for f in formats if f.get("url") and str(f["url"]).startswith("http")]
        if http_fmts:
            http_fmts.sort(key=lambda f: (f.get("height") or 0, f.get("tbr") or 0), reverse=True)
            return http_fmts[0]["url"]
        return None

    if "entries" in info and info["entries"]:
        details = {
            "contents": [],
            "title": info.get("title") or "Playlist",
            "total_size": 0,
            "header": "",
        }
        for entry in info["entries"]:
            if not entry:
                continue
            direct = _pick_best_url(entry)
            if not direct:
                continue
            ext = entry.get("ext") or "mp4"
            title = entry.get("title") or "video"
            fname = title if title.lower().endswith(f".{ext.lower()}") else f"{title}.{ext}"
            details["contents"].append({"filename": fname, "path": "", "url": direct})
            details["total_size"] += int(entry.get("filesize") or entry.get("filesize_approx") or 0)
        if details["contents"]:
            return details
        return None

    direct = _pick_best_url(info)
    if not direct:
        return None
    ext = info.get("ext") or "mp4"
    title = info.get("title") or "video"
    fname = title if title.lower().endswith(f".{ext.lower()}") else f"{title}.{ext}"
    return {"url": direct, "filename": fname}


#  FUNCIÓN DESPACHADORA PRINCIPAL (COMPLETA)
# ===============================================================
def direct_link_generator(link):
    """direct links generator"""
    link = (link or "").strip()
    if link.lower().startswith("magnet:"):
        if Config.ALLDEBRID_API_KEY:
            return alldebrid_resolve(link)
        raise DirectDownloadLinkException(
            "ERROR: Para resolver enlaces magnet configura ALLDEBRID_API_KEY en el servidor."
        )
    domain = urlparse(link).hostname
    if not domain:
        raise DirectDownloadLinkException("ERROR: Invalid URL")
    if Config.ALLDEBRID_API_KEY:
        try:
            return alldebrid_resolve(link)
        except Exception:
            pass
    if Config.DEBRID_LINK_API:
        try:
            return debrid_link(link)
        except Exception:
            pass
    if "transfer.it" in domain:
        return transferit(link)
    elif "yadi.sk" in link or "disk.yandex." in link:
        return yandex_disk(link)
    elif any(x in domain for x in ("buzzheavier.com", "bzzhr.co", "bzzhr.to")):
        return buzzheavier(link)
    elif "gdflix" in domain:
        return gdflix(link)
    elif "hubdrive" in domain:
        return hubdrive(link)
    elif "hubcloud" in domain:
        return hubcloud(link)
    elif "sourceforge.net" in domain:
        return sourceforge(link)
    elif "instagram.com" in domain:
        return instagram(link)
    elif "devuploads" in domain:
        return devuploads(link)
    elif "lulacloud.com" in domain:
        return lulacloud(link)
    elif "uploadhaven" in domain:
        return uploadhaven(link)
    elif "fuckingfast.co" in domain:
        return fuckingfast_dl(link)
    elif "mediafile.cc" in domain:
        return mediafile(link)
    elif "mediafire.com" in domain:
        return mediafire(link)
    elif "fireload.com" in domain:
        return fireload(link)
    elif "osdn.net" in domain:
        return osdn(link)
    elif "github.com" in domain:
        return github(link)
    elif "hxfile.co" in domain:
        return hxfile(link)
    elif "1drv.ms" in domain:
        return onedrive(link)
    elif any(x in domain for x in ["pixeldrain.com", "pixeldra.in"]):
        return pixeldrain(link)
    elif "racaty" in domain:
        return racaty(link)
    elif "1fichier.com" in domain:
        return fichier(link)
    elif "solidfiles.com" in domain:
        return solidfiles(link)
    elif "krakenfiles.com" in domain:
        return krakenfiles(link)
    elif "upload.ee" in domain:
        return uploadee(link)
    elif "gofile.io" in domain:
        return gofile(link)
    elif "send.cm" in domain:
        return send_cm(link)
    elif "tmpsend.com" in domain:
        return tmpsend(link)
    elif "easyupload.io" in domain:
        return easyupload(link)
    elif "streamvid.net" in domain:
        return streamvid(link)
    elif "shrdsk.me" in domain:
        return shrdsk(link)
    elif "u.pcloud.link" in domain:
        return pcloud(link)
    elif "qiwi.gg" in domain:
        return qiwi(link)
    elif "mp4upload.com" in domain:
        return mp4upload(link)
    elif "berkasdrive.com" in domain:
        return berkasdrive(link)
    elif "swisstransfer.com" in domain:
        return swisstransfer(link)
    elif any(x in domain for x in ["akmfiles.com", "akmfls.xyz"]):
        return akmfiles(link)
    elif any(
        x in domain
        for x in [
            "dood.watch",
            "doodstream.com",
            "dood.to",
            "dood.so",
            "dood.cx",
            "dood.la",
            "dood.ws",
            "dood.sh",
            "doodstream.co",
            "dood.pm",
            "dood.wf",
            "dood.re",
            "dood.video",
            "dooood.com",
            "dood.yt",
            "doods.yt",
            "dood.stream",
            "doods.pro",
            "ds2play.com",
            "d0o0d.com",
            "ds2video.com",
            "do0od.com",
            "d000d.com",
        ]
    ):
        return doods(link)
    elif any(
        x in domain
        for x in [
            "streamtape.com",
            "streamtape.co",
            "streamtape.cc",
            "streamtape.to",
            "streamtape.net",
            "streamta.pe",
            "streamtape.xyz",
        ]
    ):
        return streamtape(link)
    elif any(x in domain for x in ["wetransfer.com", "we.tl"]):
        return wetransfer(link)
    elif any(
        x in domain
        for x in [
            "terabox.com",
            "nephobox.com",
            "4funbox.com",
            "mirrobox.com",
            "momerybox.com",
            "teraboxapp.com",
            "1024tera.com",
            "terabox.app",
            "gibibox.com",
            "goaibox.com",
            "terasharelink.com",
            "teraboxlink.com",
            "freeterabox.com",
            "1024terabox.com",
            "teraboxshare.com",
            "terafileshare.com",
            "terabox.club",
        ]
    ):
        return terabox(link)
    elif any(
        x in domain
        for x in [
            "filelions.co",
            "filelions.site",
            "filelions.live",
            "filelions.to",
            "mycloudz.cc",
            "cabecabean.lol",
            "filelions.online",
            "embedwish.com",
            "kitabmarkaz.xyz",
            "wishfast.top",
            "streamwish.to",
            "kissmovies.net",
        ]
    ):
        return filelions_and_streamwish(link)
    elif any(x in domain for x in ["streamhub.ink", "streamhub.to"]):
        return streamhub(link)
    elif any(
        x in domain
        for x in [
            "linkbox.to",
            "lbx.to",
            "teltobx.net",
            "telbx.net",
            "linkbox.cloud",
        ]
    ):
        return linkBox(link)
    elif is_share_link(link):
        if "gdtot" in domain:
            return gdtot(link)
        elif "filepress" in domain:
            return filepress(link)
        else:
            return sharer_scraper(link)
    elif any(
        x in domain
        for x in [
            "anonfiles.com",
            "zippyshare.com",
            "letsupload.io",
            "hotfile.io",
            "bayfiles.com",
            "megaupload.nz",
            "letsupload.cc",
            "filechan.org",
            "myfile.is",
            "vshare.is",
            "rapidshare.nu",
            "lolabits.se",
            "openload.cc",
            "share-online.is",
            "upvid.cc",
            "uptobox.com",
            "uptobox.fr",
        ]
    ):
        raise DirectDownloadLinkException(f"ERROR: R.I.P {domain}")
    else:
        if yt_res := ytdlp_extract(link):
            return yt_res
        raise DirectDownloadLinkException(f"No Direct link function found for {link}")
# ===============================================================
#  MANEJADOR DE VERCEL (VERSIÓN FINAL Y CORREGIDA)
# ===============================================================
class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Manejar preflight OPTIONS primero
        if self.command == 'OPTIONS':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()
            return

        try:
            query_components = parse_qs(urlparse(self.path).query)
            url_to_process = query_components.get('url', [None])[0]

            if not url_to_process:
                self.send_json_response({"error": "Parámetro 'url' no encontrado."}, 400)
                return

            result = direct_link_generator(url_to_process)
            self.send_json_response(result, 200)

        except DirectDownloadLinkException as e:
            self.send_json_response({"error": str(e)}, 400)

        except Exception as e:
            error_payload = {
                "error": "Error Interno del Servidor",
                "details": f"Tipo: {type(e).__name__}, Mensaje: {str(e)}"
            }
            self.send_json_response(error_payload, 500)

    def send_json_response(self, data, status_code):
        """Método auxiliar para enviar respuestas JSON correctamente"""
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

        json_data = json.dumps(data, default=str, ensure_ascii=False)
        self.wfile.write(json_data.encode('utf-8'))

    def do_OPTIONS(self):
        """Manejar solicitudes OPTIONS para CORS"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()