"""Unit and integration tests for NESS Link."""

import base64
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request

from lxml.etree import HTML

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import server
from nesslink import DirectDownloadLinkException, direct_link_generator
from nesslink.extractors.mediafire import extract_mediafire_from_html
from nesslink.extractors.tiktok import build_tiktok_response
from nesslink.extractors.ytdlp import build_format_choices
from nesslink.status import get_engine_status


class TestRouter(unittest.TestCase):
    def test_invalid_url_raises(self):
        with self.assertRaises(DirectDownloadLinkException):
            direct_link_generator("not-a-valid-url")

    def test_dead_host_raises_rip(self):
        with self.assertRaises(DirectDownloadLinkException) as ctx:
            direct_link_generator("https://zippyshare.com/v/abc123/file.html")
        self.assertIn("R.I.P", str(ctx.exception))

    def test_magnet_without_alldebrid_raises_friendly_error(self):
        with self.assertRaises(DirectDownloadLinkException) as ctx:
            direct_link_generator(
                "magnet:?xt=urn:btih:0123456789abcdef0123456789abcdef01234567"
            )
        self.assertIn("ALLDEBRID_API_KEY", str(ctx.exception))


class TestMediaFireParser(unittest.TestCase):
    def test_extracts_direct_href_and_filename(self):
        html = """
        <a id="downloadButton" aria-label="Download file"
           href="https://download2325.mediafire.com/tok/key/sample.rar">Download</a>
        <div class="dl-info"><div class="filename">sample.rar</div></div>
        """
        url, fname = extract_mediafire_from_html(HTML(html))
        self.assertEqual(url, "https://download2325.mediafire.com/tok/key/sample.rar")
        self.assertEqual(fname, "sample.rar")

    def test_extracts_base64_scrambled_url(self):
        encoded = base64.b64encode(
            b"https://download999.mediafire.com/tok/key/archive.zip"
        ).decode()
        html = f"""
        <a id="downloadButton" href="#" data-scrambled-url="{encoded}">Download</a>
        <div class="dl-btn-label" title="archive.zip">archive</div>
        """
        url, fname = extract_mediafire_from_html(HTML(html))
        self.assertEqual(url, "https://download999.mediafire.com/tok/key/archive.zip")
        self.assertEqual(fname, "archive.zip")


class TestYtDlpFormatSelection(unittest.TestCase):
    def test_prefers_direct_http_mp4_over_hls_and_includes_audio(self):
        sample_entry = {
            "formats": [
                {
                    "url": "https://manifest.googlevideo.com/api/manifest/hls_playlist/1080.m3u8",
                    "protocol": "m3u8_native",
                    "ext": "mp4",
                    "height": 1080,
                    "vcodec": "avc1",
                    "acodec": "mp4a",
                    "tbr": 3000,
                },
                {
                    "url": "https://cdn.example.com/video_720.mp4",
                    "protocol": "https",
                    "ext": "mp4",
                    "height": 720,
                    "vcodec": "avc1",
                    "acodec": "mp4a",
                    "tbr": 1500,
                    "filesize": 12_000_000,
                },
                {
                    "url": "https://cdn.example.com/audio.m4a",
                    "protocol": "https",
                    "ext": "m4a",
                    "vcodec": "none",
                    "acodec": "mp4a",
                    "abr": 128,
                    "filesize": 2_500_000,
                },
            ]
        }
        choices = build_format_choices(sample_entry)
        self.assertGreaterEqual(len(choices), 2)
        self.assertEqual(choices[0]["url"], "https://cdn.example.com/video_720.mp4")
        self.assertTrue(choices[0]["direct"])
        self.assertEqual(choices[-1]["label"], "Audio M4A")


class TestTikTokBuilder(unittest.TestCase):
    def test_video_builds_hd_sd_audio_choices(self):
        payload = {
            "id": "123456",
            "title": "Demo clip #test",
            "hdplay": "https://cdn.example.com/hd.mp4",
            "hd_size": 2_000_000,
            "play": "https://cdn.example.com/sd.mp4",
            "size": 1_000_000,
            "music": "https://cdn.example.com/audio.mp3",
        }
        res = build_tiktok_response(payload)
        self.assertEqual(res["url"], "https://cdn.example.com/sd.mp4")
        self.assertTrue(res["filename"].endswith(".mp4"))
        self.assertEqual(len(res["formats"]), 3)
        self.assertEqual(res["formats"][0]["label"], "MP4 H.264 (Sin marca)")
        self.assertEqual(res["formats"][1]["label"], "HD MP4 (HEVC)")

    def test_slideshow_builds_contents_folder(self):
        payload = {
            "id": "999",
            "title": "Photo set",
            "images": [
                "https://cdn.example.com/1.jpg",
                "https://cdn.example.com/2.jpg",
            ],
            "music": "https://cdn.example.com/bg.mp3",
        }
        res = build_tiktok_response(payload)
        self.assertIn("contents", res)
        self.assertEqual(len(res["contents"]), 3)


class TestEngineStatusAndServer(unittest.TestCase):
    def test_engine_status_shape(self):
        st = get_engine_status()
        self.assertEqual(st["status"], "ok")
        self.assertEqual(st["service"], "ness-link")
        for key in ("yt_dlp", "terabox_cookie", "alldebrid", "debrid_link"):
            self.assertIn(key, st["capabilities"])
            self.assertIsInstance(st["capabilities"][key], bool)

    def test_http_endpoints(self):
        srv = server.http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), server.NessLinkHandler
        )
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            health = json.loads(
                urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5).read()
            )
            self.assertEqual(health["status"], "ok")

            status = json.loads(
                urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/status", timeout=5
                ).read()
            )
            self.assertIn("capabilities", status)

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/manifest.json", timeout=5
            ) as resp:
                self.assertIn("manifest+json", resp.headers.get("Content-Type", ""))
                manifest = json.loads(resp.read())
                self.assertEqual(manifest["short_name"], "NESS Link")
                self.assertIn("share_target", manifest)

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/sw.js", timeout=5
            ) as resp:
                self.assertIn("CACHE_NAME", resp.read().decode("utf-8"))

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/icon-192.png", timeout=5
            ) as resp:
                self.assertEqual(resp.read(8), b"\x89PNG\r\n\x1a\n")

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/generate", timeout=5
                )
            self.assertEqual(ctx.exception.code, 400)
            ctx.exception.close()
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
