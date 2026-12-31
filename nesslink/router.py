"""Central URL router / dispatcher for NESS Link."""

from urllib.parse import urlparse

from .cache import get_cached, set_cached
from .config import Config, is_share_link
from .exceptions import DirectDownloadLinkException
from .security import host_matches, validate_public_url
from .shorteners import expand_short_url, is_shortener_domain
from .extractors.alldebrid import alldebrid_resolve
from .extractors.arxiv import arxiv
from .extractors.audio import bandcamp, soundcloud
from .extractors.cloud_hosts import (
    buzzheavier,
    gdflix,
    hubcloud,
    hubdrive,
    pixeldrain,
    sourceforge,
)
from .extractors.dailymotion import dailymotion
from .extractors.debrid_link import debrid_link
from .extractors.facebook import facebook
from .extractors.gdocs import gdocs
from .extractors.gdrive import gdrive
from .extractors.gofile import gofile
from .extractors.imgur import imgur
from .extractors.instagram import instagram
from .extractors.legacy_hosts import (
    akmfiles,
    berkasdrive,
    devuploads,
    doods,
    fichier,
    filelions_and_streamwish,
    filepress,
    fireload,
    fuckingfast_dl,
    gdtot,
    github,
    hxfile,
    krakenfiles,
    linkBox,
    lulacloud,
    mediafile,
    mp4upload,
    onedrive,
    osdn,
    pcloud,
    qiwi,
    racaty,
    send_cm,
    sharer_scraper,
    shrdsk,
    solidfiles,
    streamhub,
    streamtape,
    streamvid,
    swisstransfer,
    tmpsend,
    uploadee,
    uploadhaven,
    wetransfer,
    yandex_disk,
)
from .extractors.mediafire import mediafire
from .extractors.pinterest import pinterest
from .extractors.pixiv import pixiv
from .extractors.reddit import reddit
from .extractors.telegram import telegram
from .extractors.terabox import terabox
from .extractors.threads import threads
from .extractors.tiktok import tiktok
from .extractors.transferit import transferit
from .extractors.twitch import twitch
from .extractors.twitter import twitter
from .extractors.ytdlp import ytdlp_extract

DOOD_DOMAINS = (
    "dood.watch", "doodstream.com", "dood.to", "dood.so", "dood.cx", "dood.la",
    "dood.ws", "dood.sh", "doodstream.co", "dood.pm", "dood.wf", "dood.re",
    "dood.video", "dooood.com", "dood.yt", "doods.yt", "dood.stream", "doods.pro",
    "ds2play.com", "d0o0d.com", "ds2video.com", "do0od.com", "d000d.com",
)

STREAMTAPE_DOMAINS = (
    "streamtape.com", "streamtape.co", "streamtape.cc", "streamtape.to",
    "streamtape.net", "streamta.pe", "streamtape.xyz",
)

TERABOX_DOMAINS = (
    "terabox.com", "nephobox.com", "4funbox.com", "mirrobox.com", "momerybox.com",
    "teraboxapp.com", "1024tera.com", "terabox.app", "gibibox.com", "goaibox.com",
    "terasharelink.com", "teraboxlink.com", "freeterabox.com", "1024terabox.com",
    "teraboxshare.com", "terafileshare.com", "terabox.club",
)

FILELIONS_STREAMWISH_DOMAINS = (
    "filelions.co", "filelions.site", "filelions.live", "filelions.to",
    "mycloudz.cc", "cabecabean.lol", "filelions.online", "embedwish.com",
    "kitabmarkaz.xyz", "wishfast.top", "streamwish.to", "kissmovies.net",
)

DEAD_DOMAINS = (
    "anonfiles.com", "zippyshare.com", "letsupload.io", "hotfile.io",
    "bayfiles.com", "megaupload.nz", "letsupload.cc", "filechan.org",
    "myfile.is", "vshare.is", "rapidshare.nu", "lolabits.se",
    "openload.cc", "share-online.is", "upvid.cc", "uptobox.com", "uptobox.fr",
)


def direct_link_generator(link: str, bypass_cache: bool = False):
    """Resolve a shared URL or magnet link into direct download URL(s)."""
    link = (link or "").strip()
    if not bypass_cache:
        cached = get_cached(link)
        if cached is not None:
            return cached

    result = _resolve_link(link)
    if result is not None and not bypass_cache:
        set_cached(link, result)
    return result


def _resolve_link(link: str):
    if link.lower().startswith("magnet:"):
        if Config.ALLDEBRID_API_KEY:
            return alldebrid_resolve(link)
        raise DirectDownloadLinkException(
            "ERROR: Para resolver enlaces magnet configura ALLDEBRID_API_KEY en el servidor."
        )

    domain = validate_public_url(link)
    if is_shortener_domain(domain):
        link = expand_short_url(link)
        domain = validate_public_url(link)

    is_direct_media = host_matches(
        domain,
        "tiktok.com",
        "youtube.com",
        "youtu.be",
        "x.com",
        "twitter.com",
        "fxtwitter.com",
        "vxtwitter.com",
        "fixupx.com",
        "facebook.com",
        "fb.watch",
        "fb.com",
        "instagram.com",
        "threads.net",
        "threads.com",
        "pinterest.com",
        "pin.it",
        "pixiv.net",
        "phixiv.net",
        "reddit.com",
        "redd.it",
        "t.me",
        "telegram.me",
        "telegram.dog",
        "drive.google.com",
        "drive.usercontent.google.com",
        "bandcamp.com",
        "soundcloud.com",
        "imgur.com",
        "twitch.tv",
        "dailymotion.com",
        "dai.ly",
        "docs.google.com",
        "arxiv.org",
        "bilibili.com",
        "b23.tv",
        "nicovideo.jp",
        "nico.ms",
        "douyin.com",
        "xiaohongshu.com",
        "xhslink.com",
    )

    if Config.ALLDEBRID_API_KEY and not is_direct_media:
        try:
            return alldebrid_resolve(link)
        except Exception:
            pass

    if Config.DEBRID_LINK_API and not is_direct_media:
        try:
            return debrid_link(link)
        except Exception:
            pass

    if host_matches(domain, "transfer.it"):
        return transferit(link)
    if host_matches(domain, "tiktok.com"):
        return tiktok(link)
    if host_matches(domain, "x.com", "twitter.com", "fxtwitter.com", "vxtwitter.com", "fixupx.com"):
        return twitter(link)
    if host_matches(domain, "facebook.com", "fb.watch", "fb.com"):
        return facebook(link)
    if host_matches(domain, "threads.net", "threads.com"):
        return threads(link)
    if host_matches(domain, "instagram.com"):
        return instagram(link)
    if host_matches(domain, "pinterest.com", "pin.it") or ".pinterest." in domain:
        return pinterest(link)
    if host_matches(domain, "pixiv.net", "phixiv.net"):
        return pixiv(link)
    if host_matches(domain, "reddit.com", "redd.it"):
        return reddit(link)
    if host_matches(domain, "t.me", "telegram.me", "telegram.dog"):
        return telegram(link)
    if host_matches(domain, "drive.google.com", "drive.usercontent.google.com"):
        return gdrive(link)
    if host_matches(domain, "docs.google.com"):
        return gdocs(link)
    if host_matches(domain, "arxiv.org"):
        return arxiv(link)
    if host_matches(domain, "bandcamp.com"):
        return bandcamp(link)
    if host_matches(domain, "soundcloud.com"):
        return soundcloud(link)
    if host_matches(domain, "imgur.com"):
        return imgur(link)
    if host_matches(domain, "twitch.tv"):
        return twitch(link)
    if host_matches(domain, "dailymotion.com", "dai.ly"):
        return dailymotion(link)
    if host_matches(domain, "yadi.sk") or domain.startswith("disk.yandex."):
        return yandex_disk(link)
    if host_matches(domain, "buzzheavier.com", "bzzhr.co", "bzzhr.to"):
        return buzzheavier(link)
    if host_matches(domain, "gdflix.dev", "gdflix.cfd", "gdflix.dad", "gdflix.lol", "gdflix.pro", "gdflix.top", "gdflix.zip"):
        return gdflix(link)
    if host_matches(domain, "hubdrive.space", "hubdrive.fit", "hubdrive.dad", "hubdrive.art", "hubdrive.in"):
        return hubdrive(link)
    if host_matches(domain, "hubcloud.dad", "hubcloud.art", "hubcloud.ink", "hubcloud.club", "hubcloud.lol", "hubcloud.one"):
        return hubcloud(link)
    if host_matches(domain, "sourceforge.net"):
        return sourceforge(link)
    if host_matches(domain, "devuploads.com"):
        return devuploads(link)
    if host_matches(domain, "lulacloud.com"):
        return lulacloud(link)
    if host_matches(domain, "uploadhaven.com"):
        return uploadhaven(link)
    if host_matches(domain, "fuckingfast.co"):
        return fuckingfast_dl(link)
    if host_matches(domain, "mediafile.cc"):
        return mediafile(link)
    if host_matches(domain, "mediafire.com"):
        return mediafire(link)
    if host_matches(domain, "fireload.com"):
        return fireload(link)
    if host_matches(domain, "osdn.net"):
        return osdn(link)
    if host_matches(domain, "github.com"):
        return github(link)
    if host_matches(domain, "hxfile.co"):
        return hxfile(link)
    if host_matches(domain, "1drv.ms"):
        return onedrive(link)
    if host_matches(domain, "pixeldrain.com", "pixeldra.in"):
        return pixeldrain(link)
    if host_matches(domain, "racaty.io", "racaty.net"):
        return racaty(link)
    if host_matches(domain, "1fichier.com"):
        return fichier(link)
    if host_matches(domain, "solidfiles.com"):
        return solidfiles(link)
    if host_matches(domain, "krakenfiles.com"):
        return krakenfiles(link)
    if host_matches(domain, "upload.ee"):
        return uploadee(link)
    if host_matches(domain, "gofile.io"):
        return gofile(link)
    if host_matches(domain, "send.cm"):
        return send_cm(link)
    if host_matches(domain, "tmpsend.com"):
        return tmpsend(link)
    if host_matches(domain, "streamvid.net"):
        return streamvid(link)
    if host_matches(domain, "shrdsk.me"):
        return shrdsk(link)
    if host_matches(domain, "u.pcloud.link"):
        return pcloud(link)
    if host_matches(domain, "qiwi.gg"):
        return qiwi(link)
    if host_matches(domain, "mp4upload.com"):
        return mp4upload(link)
    if host_matches(domain, "berkasdrive.com"):
        return berkasdrive(link)
    if host_matches(domain, "swisstransfer.com"):
        return swisstransfer(link)
    if host_matches(domain, "akmfiles.com", "akmfls.xyz"):
        return akmfiles(link)
    if host_matches(domain, *DOOD_DOMAINS):
        return doods(link)
    if host_matches(domain, *STREAMTAPE_DOMAINS):
        return streamtape(link)
    if host_matches(domain, "wetransfer.com", "we.tl"):
        return wetransfer(link)
    if host_matches(domain, *TERABOX_DOMAINS):
        return terabox(link)
    if host_matches(domain, *FILELIONS_STREAMWISH_DOMAINS):
        return filelions_and_streamwish(link)
    if host_matches(domain, "streamhub.ink", "streamhub.to"):
        return streamhub(link)
    if host_matches(domain, "linkbox.to", "lbx.to", "teltobx.net", "telbx.net", "linkbox.cloud"):
        return linkBox(link)
    if is_share_link(link):
        if "gdtot" in domain:
            return gdtot(link)
        if "filepress" in domain:
            return filepress(link)
        return sharer_scraper(link)
    if any(x in domain for x in DEAD_DOMAINS):
        raise DirectDownloadLinkException(f"ERROR: R.I.P {domain}")

    if yt_res := ytdlp_extract(link):
        return yt_res

    raise DirectDownloadLinkException(f"No Direct link function found for {link}")
