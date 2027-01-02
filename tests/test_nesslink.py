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
from nesslink.cache import clear_cache, get_cached, set_cached
from nesslink.extractors.arxiv import extract_arxiv_id, parse_arxiv_atom_title
from nesslink.extractors.audio import extract_bandcamp_from_html
from nesslink.extractors.dailymotion import build_dailymotion_response, extract_dailymotion_id
from nesslink.extractors.facebook import extract_facebook_from_html
from nesslink.extractors.gdocs import build_gdocs_response, parse_gdocs_url
from nesslink.extractors.gdrive import extract_gdrive_file_id, parse_gdrive_confirm_html
from nesslink.extractors.imgur import build_imgur_post_response
from nesslink.extractors.instagram import (
    build_instagram_graphql_response,
    extract_instagram_from_embed_html,
)
from nesslink.extractors.mediafire import extract_mediafire_from_html
from nesslink.extractors.pinterest import extract_pinterest_from_html
from nesslink.extractors.pixiv import build_pixiv_response, extract_pixiv_id
from nesslink.extractors.reddit import build_reddit_json_response
from nesslink.extractors.telegram import extract_telegram_from_html
from nesslink.extractors.threads import extract_threads_from_html
from nesslink.extractors.tiktok import build_tiktok_response
from nesslink.extractors.transferit import decrypt_mega_attr
from nesslink.extractors.twitch import build_twitch_clip_response, extract_twitch_clip_slug
from nesslink.extractors.twitter import build_fxtwitter_response, build_vxtwitter_response
from nesslink.extractors.ytdlp import build_format_choices, format_ytdlp_error
from nesslink.security import RateLimiter, clean_filename, host_matches, validate_public_url
from nesslink.shorteners import is_shortener_domain
from nesslink.status import get_engine_status
from nesslink.stream_token import attach_stream_urls, sign_stream_token, verify_stream_token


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

    def test_dash_only_keeps_video_primary_over_audio(self):
        entry = {
            "formats": [
                {
                    "url": "https://cdn.example.com/v1080.mp4",
                    "protocol": "https",
                    "ext": "mp4",
                    "height": 1080,
                    "vcodec": "avc1.640028",
                    "acodec": "none",
                },
                {
                    "url": "https://cdn.example.com/a.m4a",
                    "protocol": "https",
                    "ext": "m4a",
                    "vcodec": "none",
                    "acodec": "mp4a.40.2",
                    "abr": 128,
                },
            ]
        }
        choices = build_format_choices(entry)
        self.assertEqual(choices[0]["kind"], "video_only")
        self.assertEqual(choices[0]["url"], "https://cdn.example.com/v1080.mp4")
        self.assertEqual(choices[-1]["kind"], "audio")

    def test_unknown_vcodec_none_mp4_is_preserved(self):
        entry = {
            "formats": [
                {
                    "url": "https://video.twimg.com/clip.mp4",
                    "protocol": "https",
                    "ext": "mp4",
                    "height": 720,
                    "vcodec": None,
                    "acodec": None,
                }
            ]
        }
        choices = build_format_choices(entry)
        self.assertEqual(len(choices), 1)
        self.assertEqual(choices[0]["url"], "https://video.twimg.com/clip.mp4")

    def test_error_mapping_to_clean_spanish(self):
        msg = format_ytdlp_error(
            Exception("\x1b[0;31mERROR:\x1b[0m [youtube] id: Sign in to confirm you're not a bot")
        )
        self.assertNotIn("\x1b", msg)
        self.assertIn("sesión", msg)
        self.assertIn("DRM", format_ytdlp_error(Exception("This video is DRM protected")))


class TestSecurity(unittest.TestCase):
    def test_ssrf_blocks_private_and_metadata_urls(self):
        blocked = [
            "http://169.254.169.254/latest/meta-data/",
            "http://127.0.0.1:8080/health",
            "http://localhost/admin",
            "http://10.0.0.1/secret",
            "file:///etc/passwd",
            "https://example.com:6379/test",
        ]
        for bad in blocked:
            with self.assertRaises(DirectDownloadLinkException, msg=f"Should block {bad}"):
                validate_public_url(bad)

    def test_host_matches_rejects_lookalike_substrings(self):
        self.assertTrue(host_matches("vm.tiktok.com", "tiktok.com"))
        self.assertTrue(host_matches("tiktok.com", "tiktok.com"))
        self.assertFalse(host_matches("tiktok.com.evil.tld", "tiktok.com"))

    def test_clean_filename_sanitizes_and_caps_length(self):
        out = clean_filename("Hello/World:\n*bad*? " + "a" * 120, "video", "mp4")
        self.assertTrue(out.endswith(".mp4"))
        self.assertNotIn("/", out)
        self.assertNotIn("\n", out)
        self.assertLessEqual(len(out), 94)

    def test_rate_limiter_enforces_per_ip_cap(self):
        rl = RateLimiter(max_requests=3, window_seconds=60)
        self.assertTrue(rl.allow("1.2.3.4"))
        self.assertTrue(rl.allow("1.2.3.4"))
        self.assertTrue(rl.allow("1.2.3.4"))
        self.assertFalse(rl.allow("1.2.3.4"))
        self.assertTrue(rl.allow("5.6.7.8"))

    def test_cache_skips_password_urls(self):
        clear_cache()
        set_cached("https://example.com/file::secret123", {"url": "https://cdn.example.com/x"}, ttl=60)
        self.assertIsNone(get_cached("https://example.com/file::secret123"))

    def test_validate_public_url_fails_closed_on_unresolvable_host(self):
        with self.assertRaises(DirectDownloadLinkException):
            validate_public_url("https://nonexistent-host-xyz-12345.invalid/file")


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


class TestTwitterAndFacebook(unittest.TestCase):
    def test_fxtwitter_single_video_variants(self):
        tweet = {
            "id": "1845442658397049011",
            "author": {"screen_name": "SpaceX"},
            "text": "Booster catch!",
            "media": {
                "videos": [
                    {
                        "url": "https://video.twimg.com/vid/1920x1080/high.mp4",
                        "thumbnail_url": "https://pbs.twimg.com/thumb.jpg",
                        "duration": 42.5,
                        "variants": [
                            {"content_type": "video/mp4", "bitrate": 2176000, "url": "https://video.twimg.com/vid/1920x1080/high.mp4"},
                            {"content_type": "video/mp4", "bitrate": 832000, "url": "https://video.twimg.com/vid/1280x720/mid.mp4"},
                            {"content_type": "application/x-mpegURL", "url": "https://video.twimg.com/master.m3u8"},
                        ],
                    }
                ]
            },
        }
        res = build_fxtwitter_response(tweet)
        self.assertEqual(res["url"], "https://video.twimg.com/vid/1920x1080/high.mp4")
        self.assertEqual(len(res["formats"]), 2)
        self.assertEqual(res["formats"][0]["label"], "1080p MP4")
        self.assertEqual(res["duration"], 42)
        self.assertEqual(res["thumbnail"], "https://pbs.twimg.com/thumb.jpg")

    def test_fxtwitter_single_photo_uses_orig(self):
        tweet = {
            "id": "999",
            "author": {"screen_name": "user"},
            "text": "Photo post",
            "media": {"photos": [{"url": "https://pbs.twimg.com/media/ABC123.jpg"}]},
        }
        res = build_fxtwitter_response(tweet)
        self.assertIn("name=orig", res["url"])
        self.assertTrue(res["filename"].endswith(".jpg"))

    def test_fxtwitter_multi_media_returns_folder(self):
        tweet = {
            "id": "777",
            "author": {"screen_name": "artist"},
            "text": "Gallery",
            "possibly_sensitive": True,
            "media": {
                "photos": [
                    {"url": "https://pbs.twimg.com/media/A.jpg"},
                    {"url": "https://pbs.twimg.com/media/B.png"},
                ],
                "videos": [{"url": "https://video.twimg.com/vid/720x1280/c.mp4"}],
            },
        }
        res = build_fxtwitter_response(tweet)
        self.assertIn("contents", res)
        self.assertEqual(len(res["contents"]), 3)

    def test_vxtwitter_fallback_single_image(self):
        payload = {
            "tweetID": "555",
            "user_screen_name": "demo",
            "text": "Pic",
            "media_extended": [{"type": "image", "url": "https://pbs.twimg.com/media/Z.jpg"}],
        }
        res = build_vxtwitter_response(payload)
        self.assertIn("name=orig", res["url"])

    def test_facebook_html_extracts_hd_and_sd(self):
        html = (
            '<html><head><meta property="og:title" content="Demo Reel"/>'
            '<meta property="og:image" content="https://scontent.xx.fbcdn.net/thumb.jpg"/></head>'
            '<body>"browser_native_hd_url":"https:\\/\\/video.xx.fbcdn.net\\/hd.mp4?a=1",'
            '"browser_native_sd_url":"https:\\/\\/video.xx.fbcdn.net\\/sd.mp4?a=1"</body></html>'
        )
        res = extract_facebook_from_html(html)
        self.assertEqual(res["url"], "https://video.xx.fbcdn.net/hd.mp4?a=1")
        self.assertEqual(len(res["formats"]), 2)
        self.assertEqual(res["formats"][0]["label"], "HD MP4")
        self.assertEqual(res["formats"][1]["label"], "SD MP4")
        self.assertEqual(res["filename"], "Demo Reel.mp4")


class TestThreadsAndInstagram(unittest.TestCase):
    def test_threads_extracts_video_variants_from_sjs(self):
        payload = {
            "require": [
                {
                    "code": "POST123",
                    "caption": {"text": "Demo thread clip"},
                    "video_versions": [
                        {"width": 720, "height": 1280, "url": "https://video.cdninstagram.com/hd.mp4"},
                        {"width": 360, "height": 640, "url": "https://video.cdninstagram.com/sd.mp4"},
                    ],
                    "image_versions2": {
                        "candidates": [
                            {"width": 720, "height": 1280, "url": "https://scontent.cdninstagram.com/thumb.jpg"}
                        ]
                    },
                }
            ]
        }
        html = f'<html><body><script type="application/json" data-sjs>{json.dumps(payload)}</script></body></html>'
        res = extract_threads_from_html(html, "POST123")
        self.assertEqual(res["url"], "https://video.cdninstagram.com/hd.mp4")
        self.assertEqual(len(res["formats"]), 2)
        self.assertEqual(res["thumbnail"], "https://scontent.cdninstagram.com/thumb.jpg")
        self.assertTrue(res["filename"].endswith(".mp4"))

    def test_threads_extracts_carousel_folder(self):
        payload = {
            "post": {
                "code": "CAR99",
                "caption": {"text": "Set of 2"},
                "carousel_media": [
                    {"video_versions": [{"width": 720, "height": 1280, "url": "https://video.fbcdn.net/v1.mp4"}]},
                    {"image_versions2": {"candidates": [{"width": 1080, "height": 1080, "url": "https://scontent.fbcdn.net/p2.jpg"}]}},
                ],
            }
        }
        html = f'<html><body><script type="application/json" data-sjs>{json.dumps(payload)}</script></body></html>'
        res = extract_threads_from_html(html, "CAR99")
        self.assertIn("contents", res)
        self.assertEqual(len(res["contents"]), 2)

    def test_instagram_graphql_reel_and_carousel(self):
        reel = {
            "owner": {"username": "creator"},
            "edge_media_to_caption": {"edges": [{"node": {"text": "Cool reel"}}]},
            "is_video": True,
            "video_url": "https://scontent.cdninstagram.com/reel.mp4",
            "display_url": "https://scontent.cdninstagram.com/cover.jpg",
            "video_duration": 18.4,
        }
        res = build_instagram_graphql_response(reel, "ABC123")
        self.assertEqual(res["url"], "https://scontent.cdninstagram.com/reel.mp4")
        self.assertEqual(res["duration"], 18)
        self.assertEqual(res["thumbnail"], "https://scontent.cdninstagram.com/cover.jpg")

        carousel = {
            "owner": {"username": "creator"},
            "edge_sidecar_to_children": {
                "edges": [
                    {"node": {"is_video": False, "display_url": "https://scontent.cdninstagram.com/1.jpg"}},
                    {"node": {"is_video": True, "video_url": "https://scontent.cdninstagram.com/2.mp4"}},
                ]
            },
        }
        cres = build_instagram_graphql_response(carousel, "CAR123")
        self.assertIn("contents", cres)
        self.assertEqual(len(cres["contents"]), 2)

    def test_instagram_embed_fallback(self):
        html = r'<div>\"video_url\":\"https:\/\/scontent.cdninstagram.com\/v.mp4\",\"display_url\":\"https:\/\/scontent.cdninstagram.com\/i.jpg\"</div>'
        res = extract_instagram_from_embed_html(html, "EMB1")
        self.assertEqual(res["url"], "https://scontent.cdninstagram.com/v.mp4")
        self.assertEqual(res["thumbnail"], "https://scontent.cdninstagram.com/i.jpg")


class TestCacheStreamAndNewExtractors(unittest.TestCase):
    def test_ttl_cache_roundtrip_and_isolation(self):
        clear_cache()
        set_cached("https://example.com/a", {"url": "https://cdn.example.com/1.mp4"}, ttl=60)
        got = get_cached("https://example.com/a")
        self.assertEqual(got["url"], "https://cdn.example.com/1.mp4")
        got["url"] = "mutated"
        self.assertEqual(get_cached("https://example.com/a")["url"], "https://cdn.example.com/1.mp4")
        clear_cache()

    def test_hmac_stream_token_sign_verify_and_attach(self):
        tok = sign_stream_token("https://cdn.example.com/v.mp4", "demo.mp4", ttl=120)
        payload = verify_stream_token(tok)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["u"], "https://cdn.example.com/v.mp4")
        self.assertIsNone(verify_stream_token(tok + "tampered"))

        attached = attach_stream_urls({"url": "https://cdn.example.com/v.mp4", "filename": "demo.mp4"})
        self.assertTrue(attached["stream_url"].startswith("/api/stream?t="))

    def test_pinterest_video_and_image_extraction(self):
        vid_html = (
            '<meta property="og:title" content="DIY Lamp"/>'
            '{"url":"https://v1.pinimg.com/videos/mc/720p/ab/cd/clip.mp4"}'
            '<meta property="og:image" content="https://i.pinimg.com/736x/ab/cd/pic.jpg"/>'
        )
        res = extract_pinterest_from_html(vid_html)
        self.assertTrue(res["url"].endswith(".mp4"))
        self.assertIn("/originals/", res["thumbnail"])

        img_html = '<meta property="og:image" content="https://i.pinimg.com/564x/aa/bb/photo.jpg"/>'
        ires = extract_pinterest_from_html(img_html)
        self.assertEqual(ires["url"], "https://i.pinimg.com/originals/aa/bb/photo.jpg")

    def test_reddit_gallery_and_video(self):
        gallery_payload = [
            {
                "data": {
                    "children": [
                        {
                            "data": {
                                "id": "abc12",
                                "title": "Photo set",
                                "is_gallery": True,
                                "gallery_data": {"items": [{"media_id": "m1"}, {"media_id": "m2"}]},
                                "media_metadata": {
                                    "m1": {"m": "image/jpg", "s": {"u": "https://i.redd.it/1.jpg"}},
                                    "m2": {"m": "image/png", "s": {"u": "https://i.redd.it/2.png"}},
                                },
                            }
                        }
                    ]
                }
            }
        ]
        gres = build_reddit_json_response(gallery_payload)
        self.assertIn("contents", gres)
        self.assertEqual(len(gres["contents"]), 2)

        vid_payload = [
            {
                "data": {
                    "children": [
                        {
                            "data": {
                                "id": "vid99",
                                "title": "Cool clip",
                                "is_video": True,
                                "secure_media": {
                                    "reddit_video": {
                                        "fallback_url": "https://v.redd.it/x/DASH_720.mp4",
                                        "hls_url": "https://v.redd.it/x/HLSPlaylist.m3u8",
                                        "height": 720,
                                        "duration": 15,
                                    }
                                },
                            }
                        }
                    ]
                }
            }
        ]
        vres = build_reddit_json_response(vid_payload)
        self.assertEqual(vres["url"], "https://v.redd.it/x/DASH_720.mp4")
        self.assertEqual(len(vres["formats"]), 2)
        self.assertEqual(vres["duration"], 15)

    def test_facebook_photo_album_extraction(self):
        html = (
            '<meta property="og:title" content="Trip Album"/>'
            '"photo_image":{"uri":"https:\\/\\/scontent.xx.fbcdn.net\\/1.jpg"}'
            '"photo_image":{"uri":"https:\\/\\/scontent.xx.fbcdn.net\\/2.jpg"}'
        )
        res = extract_facebook_from_html(html)
        self.assertIn("contents", res)
        self.assertEqual(len(res["contents"]), 2)

    def test_shortener_domain_detection(self):
        self.assertTrue(is_shortener_domain("t.co"))
        self.assertTrue(is_shortener_domain("bit.ly"))
        self.assertTrue(is_shortener_domain("tinyurl.com"))
        self.assertFalse(is_shortener_domain("bit.ly.evil.tld"))
        self.assertFalse(is_shortener_domain("youtube.com"))

    def test_telegram_video_and_album_parsing(self):
        vid_html = (
            '<div class="tgme_widget_message_text">Nuevo trailer</div>'
            '<i class="tgme_widget_message_video_thumb" style="background-image:url(\'https://cdn4.telesco.pe/thumb.jpg\')"></i>'
            '<video src="https://cdn4.telesco.pe/video.mp4"></video>'
        )
        vres = extract_telegram_from_html(vid_html, "noticias", "42")
        self.assertEqual(vres["url"], "https://cdn4.telesco.pe/video.mp4")
        self.assertEqual(vres["thumbnail"], "https://cdn4.telesco.pe/thumb.jpg")
        self.assertEqual(vres["filename"], "Nuevo trailer.mp4")

        alb_html = (
            '<a class="tgme_widget_message_photo_wrap" style="background-image:url(\'https://cdn4.telesco.pe/1.jpg\')"></a>'
            '<a class="tgme_widget_message_photo_wrap" style="background-image:url(\'https://cdn4.telesco.pe/2.jpg\')"></a>'
        )
        ares = extract_telegram_from_html(alb_html, "fotos", "99")
        self.assertIn("contents", ares)
        self.assertEqual(len(ares["contents"]), 2)

    def test_gdrive_id_and_confirm_form(self):
        fid = extract_gdrive_file_id("https://drive.google.com/file/d/1AbCdEfGhIjKlMnOpQr/view?usp=sharing")
        self.assertEqual(fid, "1AbCdEfGhIjKlMnOpQr")
        html = (
            '<span class="uc-name-size"><a href="/open?id=1AbCdEfGhIjKlMnOpQr">backup.zip</a></span>'
            '<form id="download-form" action="https://drive.usercontent.google.com/download">'
            '<input type="hidden" name="uuid" value="xyz-123"/>'
            '<input type="hidden" name="confirm" value="t"/></form>'
        )
        res = parse_gdrive_confirm_html(html, fid)
        self.assertEqual(res["filename"], "backup.zip")
        self.assertIn("uuid=xyz-123", res["url"])
        self.assertIn("confirm=t", res["url"])

    def test_bandcamp_track_and_album(self):
        single = {
            "artist": "Synth Artist",
            "current": {"title": "Night Drive"},
            "trackinfo": [
                {"title": "Night Drive", "duration": 215.2, "file": {"mp3-128": "https://t4.bcbits.com/stream/1.mp3"}}
            ],
        }
        import html as html_mod
        h1 = f'<meta property="og:image" content="https://f4.bcbits.com/img/a1.jpg"/><script data-tralbum="{html_mod.escape(json.dumps(single))}"></script>'
        r1 = extract_bandcamp_from_html(h1)
        self.assertEqual(r1["url"], "https://t4.bcbits.com/stream/1.mp3")
        self.assertEqual(r1["duration"], 215)
        self.assertEqual(r1["thumbnail"], "https://f4.bcbits.com/img/a1.jpg")

        album = {
            "artist": "Synth Artist",
            "current": {"title": "EP"},
            "trackinfo": [
                {"title": "Intro", "file": {"mp3-128": "https://t4.bcbits.com/stream/1.mp3"}},
                {"title": "Outro", "file": {"mp3-128": "https://t4.bcbits.com/stream/2.mp3"}},
            ],
        }
        h2 = f'<script data-tralbum="{html_mod.escape(json.dumps(album))}"></script>'
        r2 = extract_bandcamp_from_html(h2)
        self.assertIn("contents", r2)
        self.assertEqual(len(r2["contents"]), 2)

    def test_imgur_single_gifv_and_album(self):
        post = {
            "title": "Cat GIF",
            "media": [{"id": "abc12", "url": "https://i.imgur.com/abc12.gifv", "mime_type": "video/mp4"}],
        }
        r1 = build_imgur_post_response(post, "abc12")
        self.assertEqual(r1["url"], "https://i.imgur.com/abc12.mp4")

        album = {
            "title": "Photo Dump",
            "media": [
                {"id": "p1", "url": "https://i.imgur.com/p1.jpg", "mime_type": "image/jpeg"},
                {"id": "v2", "url": "https://i.imgur.com/v2.mp4", "mime_type": "video/mp4"},
            ],
        }
        r2 = build_imgur_post_response(album, "alb1")
        self.assertIn("contents", r2)
        self.assertEqual(len(r2["contents"]), 2)

    def test_twitch_clip_slug_and_qualities(self):
        self.assertEqual(extract_twitch_clip_slug("https://clips.twitch.tv/AwkwardHelplessSalamanderSwiftRage"), "AwkwardHelplessSalamanderSwiftRage")
        self.assertEqual(extract_twitch_clip_slug("https://www.twitch.tv/shroud/clip/CoolSlug123"), "CoolSlug123")
        clip = {
            "title": "Insane clutch",
            "durationSeconds": 28,
            "thumbnailURL": "https://clips-media-assets2.twitch.tv/thumb.jpg",
            "broadcaster": {"displayName": "Shroud"},
            "videoQualities": [
                {"quality": "720", "frameRate": 60, "sourceURL": "https://production.assets.clips.twitchcdn.net/720.mp4"},
                {"quality": "1080", "frameRate": 60, "sourceURL": "https://production.assets.clips.twitchcdn.net/1080.mp4"},
            ],
            "playbackAccessToken": {"signature": "sig123", "value": '{"clip":"x"}'},
        }
        res = build_twitch_clip_response(clip, "CoolSlug123")
        self.assertIn("1080.mp4", res["url"])
        self.assertIn("sig=sig123", res["url"])
        self.assertEqual(len(res["formats"]), 2)
        self.assertEqual(res["formats"][0]["label"], "1080p60 MP4")
        self.assertEqual(res["duration"], 28)

    def test_dailymotion_id_and_metadata(self):
        self.assertEqual(extract_dailymotion_id("https://www.dailymotion.com/video/x8abcde"), "x8abcde")
        self.assertEqual(extract_dailymotion_id("https://dai.ly/x8abcde"), "x8abcde")
        meta = {
            "title": "Demo Clip",
            "duration": 95,
            "posters": {"720": "https://s1.dmcdn.net/thumb.jpg"},
            "qualities": {
                "720": [{"type": "video/mp4", "url": "https://cdn.dmcdn.net/720.mp4"}],
                "480": [{"type": "video/mp4", "url": "https://cdn.dmcdn.net/480.mp4"}],
                "auto": [{"type": "application/x-mpegURL", "url": "https://cdn.dmcdn.net/master.m3u8"}],
            },
        }
        res = build_dailymotion_response(meta, "x8abcde")
        self.assertEqual(res["url"], "https://cdn.dmcdn.net/720.mp4")
        self.assertEqual(len(res["formats"]), 2)
        self.assertEqual(res["duration"], 95)

    def test_gdocs_sheets_slides_exports(self):
        self.assertEqual(
            parse_gdocs_url("https://docs.google.com/document/u/0/d/1AbCdEfGhIjKlMnOpQr/edit"),
            ("document", "1AbCdEfGhIjKlMnOpQr"),
        )
        doc = build_gdocs_response("document", "1AbCdEfGhIjKlMnOpQr", "Proyecto Final - Documentos de Google")
        self.assertEqual(doc["filename"], "Proyecto Final.pdf")
        self.assertEqual(len(doc["formats"]), 4)
        self.assertEqual(doc["formats"][1]["ext"], "docx")

        sheet = build_gdocs_response("spreadsheets", "1AbCdEfGhIjKlMnOpQr", "Presupuesto - Google Sheets")
        self.assertEqual(sheet["filename"], "Presupuesto.xlsx")
        self.assertEqual([f["ext"] for f in sheet["formats"]], ["xlsx", "pdf", "csv"])

    def test_arxiv_id_and_atom_title(self):
        self.assertEqual(extract_arxiv_id("https://arxiv.org/abs/1706.03762v7"), "1706.03762v7")
        self.assertEqual(extract_arxiv_id("https://arxiv.org/pdf/hep-th/9901001.pdf"), "hep-th/9901001")
        xml = "<feed><title>ArXiv Query</title><entry><title>Attention Is\n  All You Need</title></entry></feed>"
        self.assertEqual(parse_arxiv_atom_title(xml), "Attention Is All You Need")

    def test_pixiv_single_manga_and_ugoira(self):
        self.assertEqual(extract_pixiv_id("https://www.pixiv.net/en/artworks/100000000"), "100000000")
        self.assertEqual(extract_pixiv_id("https://www.pixiv.net/member_illust.php?mode=medium&illust_id=55555"), "55555")

        body = {
            "illustId": "100000000",
            "title": "Artwork",
            "userName": "Artist",
            "illustType": 0,
            "urls": {
                "original": "https://i.pximg.net/img-original/img/100000000_p0.png",
                "regular": "https://i.pximg.net/img-master/img/100000000_p0_master1200.jpg",
            },
        }
        r1 = build_pixiv_response(body)
        self.assertEqual(r1["url"], "https://i.pixiv.re/img-original/img/100000000_p0.png")
        self.assertEqual(r1["filename"], "Artist - Artwork.png")

        pages = [
            {"urls": {"original": "https://i.pximg.net/img-original/1_p0.jpg", "small": "https://i.pximg.net/small/1_p0.jpg"}},
            {"urls": {"original": "https://i.pximg.net/img-original/1_p1.jpg", "small": "https://i.pximg.net/small/1_p1.jpg"}},
        ]
        r2 = build_pixiv_response(body, pages=pages)
        self.assertIn("contents", r2)
        self.assertEqual(len(r2["contents"]), 2)
        self.assertTrue(r2["contents"][0]["url"].startswith("https://i.pixiv.re/"))

        ug_body = {**body, "illustType": 2}
        r3 = build_pixiv_response(ug_body, ugoira_meta={"originalSrc": "https://i.pximg.net/img-zip-ugoira/100000000_ugoira1920x1080.zip"})
        self.assertTrue(r3["url"].endswith(".zip"))
        self.assertTrue(r3["url"].startswith("https://i.pixiv.re/"))

    def test_transferit_decrypts_real_filename(self):
        attr = decrypt_mega_attr(
            "mjc4SAwyrCftYp01hfJZtMJ_Cao_sPj-SZYrCYD4YiXWGflFd_gW72hvSpOPG58UmY2yCq6rB0UxLz9OpQeh6AKNWvLoBE_pd56pfUI5eV9bcXZcUQZrWTy-SwEvA_OC",
            "zpuCHC8_JPZkIuP7jAM2N8fJxzzW-ysgTbW_uXzEVgM",
        )
        self.assertEqual(attr.get("n"), "Beast.Games.S03E06.2026.WEB-DL.1080p.mkv")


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
                self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
                self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")

            for forbidden in ("/server.py", "/requirements.txt", "/nesslink/", "/.git/config"):
                with self.assertRaises(urllib.error.HTTPError, msg=f"Should 404 {forbidden}") as ctx:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}{forbidden}", timeout=5)
                self.assertEqual(ctx.exception.code, 404)
                ctx.exception.close()

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/stream?t=invalid.token", timeout=5
                )
            self.assertEqual(ctx.exception.code, 403)
            ctx.exception.close()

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
