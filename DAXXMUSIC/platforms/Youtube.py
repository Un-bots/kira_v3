import asyncio
import glob
import os
import random
import re
from typing import Union

import yt_dlp
from pyrogram.enums import MessageEntityType
from pyrogram.types import Message
from youtubesearchpython.__future__ import VideosSearch

from DAXXMUSIC.utils.database import is_on_off
from DAXXMUSIC.utils.formatters import time_to_seconds


# ====================== COOKIES (optional) ======================


def cookie_txt_file():
    """Return the path of a random cookies/*.txt file, or None if there is none.

    Cookies are optional: without them yt-dlp still works for most videos.
    """
    files = glob.glob(os.path.join(os.getcwd(), "cookies", "*.txt"))
    return random.choice(files) if files else None


def _cookie_opts() -> dict:
    path = cookie_txt_file()
    return {"cookiefile": path} if path else {}


def _cookie_args() -> list:
    path = cookie_txt_file()
    return ["--cookies", path] if path else []


# ====================== HELPERS ======================


async def _run(*args) -> tuple:
    """Run a command without a shell (no command injection) -> (stdout, stderr)."""
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out, err = await proc.communicate()
    return out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


def _fmt_duration(seconds) -> Union[str, None]:
    if not seconds:
        return None
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _clean(link: str, videoid=None, base: str = "") -> str:
    if videoid:
        link = base + link
    if "&" in link:
        link = link.split("&")[0]
    return link


async def _ytdlp_info(link: str) -> dict:
    """Fallback metadata lookup via yt-dlp (used if the search library breaks)."""
    loop = asyncio.get_running_loop()

    def work():
        opts = {
            "quiet": True,
            "no_warnings": True,
            "nocheckcertificate": True,
            "default_search": "ytsearch1",
            **_cookie_opts(),
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(link, download=False)
        if info and "entries" in info:
            info = info["entries"][0]
        return info

    return await loop.run_in_executor(None, work)


async def check_file_size(link: str):
    async def get_format_info(link):
        out, err = await _run(
            "yt-dlp", *_cookie_args(), "-J", "--no-warnings", link
        )
        if not out:
            print(f"Error:\n{err}")
            return None
        import json

        return json.loads(out)

    def parse_size(formats):
        total_size = 0
        for fmt in formats:
            if "filesize" in fmt and fmt["filesize"]:
                total_size += fmt["filesize"]
        return total_size

    info = await get_format_info(link)
    if info is None:
        return None
    formats = info.get("formats", [])
    if not formats:
        print("No formats found.")
        return None
    return parse_size(formats)


# ====================== YOUTUBE API ======================


class YouTubeAPI:
    def __init__(self):
        self.base = "https://www.youtube.com/watch?v="
        self.regex = r"(?:youtube\.com|youtu\.be)"
        self.listbase = "https://youtube.com/playlist?list="

    async def exists(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        return bool(re.search(self.regex, link))

    async def url(self, message_1: Message) -> Union[str, None]:
        messages = [message_1]
        if message_1.reply_to_message:
            messages.append(message_1.reply_to_message)
        text = ""
        offset = None
        length = None
        for message in messages:
            if offset:
                break
            if message.entities:
                for entity in message.entities:
                    if entity.type == MessageEntityType.URL:
                        text = message.text or message.caption
                        offset, length = entity.offset, entity.length
                        break
            elif message.caption_entities:
                for entity in message.caption_entities:
                    if entity.type == MessageEntityType.TEXT_LINK:
                        return entity.url
        if offset in (None,):
            return None
        return text[offset : offset + length]

    async def details(self, link: str, videoid: Union[bool, str] = None):
        link = _clean(link, videoid, self.base)
        try:
            results = VideosSearch(link, limit=1)
            for result in (await results.next())["result"]:
                title = result["title"]
                duration_min = result["duration"]
                thumbnail = result["thumbnails"][0]["url"].split("?")[0]
                vidid = result["id"]
                if str(duration_min) == "None":
                    duration_sec = 0
                else:
                    duration_sec = int(time_to_seconds(duration_min))
            return title, duration_min, duration_sec, thumbnail, vidid
        except Exception:
            info = await _ytdlp_info(link)
            duration_sec = int(info.get("duration") or 0)
            return (
                info.get("title"),
                _fmt_duration(duration_sec),
                duration_sec,
                info.get("thumbnail"),
                info.get("id"),
            )

    async def title(self, link: str, videoid: Union[bool, str] = None):
        return (await self.details(link, videoid))[0]

    async def duration(self, link: str, videoid: Union[bool, str] = None):
        return (await self.details(link, videoid))[1]

    async def thumbnail(self, link: str, videoid: Union[bool, str] = None):
        return (await self.details(link, videoid))[3]

    async def video(self, link: str, videoid: Union[bool, str] = None):
        link = _clean(link, videoid, self.base)
        out, err = await _run(
            "yt-dlp",
            *_cookie_args(),
            "-g",
            "-f",
            "best[height<=?720][width<=?1280]",
            link,
        )
        if out:
            return 1, out.split("\n")[0]
        return 0, err

    async def playlist(self, link, limit, user_id, videoid: Union[bool, str] = None):
        if videoid:
            link = self.listbase + link
        if "&" in link:
            link = link.split("&")[0]
        out, _err = await _run(
            "yt-dlp",
            "-i",
            "--get-id",
            "--flat-playlist",
            *_cookie_args(),
            "--playlist-end",
            str(int(limit)),
            "--skip-download",
            link,
        )
        return [x for x in out.split("\n") if x]

    async def track(self, link: str, videoid: Union[bool, str] = None):
        link = _clean(link, videoid, self.base)
        try:
            results = VideosSearch(link, limit=1)
            for result in (await results.next())["result"]:
                title = result["title"]
                duration_min = result["duration"]
                vidid = result["id"]
                yturl = result["link"]
                thumbnail = result["thumbnails"][0]["url"].split("?")[0]
        except Exception:
            info = await _ytdlp_info(link)
            title = info.get("title")
            duration_min = _fmt_duration(info.get("duration"))
            vidid = info.get("id")
            yturl = info.get("webpage_url") or self.base + str(vidid)
            thumbnail = info.get("thumbnail")
        track_details = {
            "title": title,
            "link": yturl,
            "vidid": vidid,
            "duration_min": duration_min,
            "thumb": thumbnail,
        }
        return track_details, vidid

    async def formats(self, link: str, videoid: Union[bool, str] = None):
        link = _clean(link, videoid, self.base)
        ytdl_opts = {"quiet": True, **_cookie_opts()}
        ydl = yt_dlp.YoutubeDL(ytdl_opts)
        with ydl:
            formats_available = []
            r = ydl.extract_info(link, download=False)
            for fmt in r["formats"]:
                try:
                    str(fmt["format"])
                except Exception:
                    continue
                if "dash" not in str(fmt["format"]).lower():
                    try:
                        fmt["format"]
                        fmt["filesize"]
                        fmt["format_id"]
                        fmt["ext"]
                        fmt["format_note"]
                    except Exception:
                        continue
                    formats_available.append(
                        {
                            "format": fmt["format"],
                            "filesize": fmt["filesize"],
                            "format_id": fmt["format_id"],
                            "ext": fmt["ext"],
                            "format_note": fmt["format_note"],
                            "yturl": link,
                        }
                    )
        return formats_available, link

    async def slider(
        self,
        link: str,
        query_type: int,
        videoid: Union[bool, str] = None,
    ):
        link = _clean(link, videoid, self.base)
        a = VideosSearch(link, limit=10)
        result = (await a.next()).get("result")
        title = result[query_type]["title"]
        duration_min = result[query_type]["duration"]
        vidid = result[query_type]["id"]
        thumbnail = result[query_type]["thumbnails"][0]["url"].split("?")[0]
        return title, duration_min, thumbnail, vidid

    async def download(
        self,
        link: str,
        mystic,
        video: Union[bool, str] = None,
        videoid: Union[bool, str] = None,
        songaudio: Union[bool, str] = None,
        songvideo: Union[bool, str] = None,
        format_id: Union[bool, str] = None,
        title: Union[bool, str] = None,
    ) -> str:
        if videoid:
            link = self.base + link
        loop = asyncio.get_running_loop()
        os.makedirs("downloads", exist_ok=True)

        def _base_opts() -> dict:
            return {
                "geo_bypass": True,
                "nocheckcertificate": True,
                "quiet": True,
                "no_warnings": True,
                **_cookie_opts(),
            }

        def audio_dl():
            opts = {
                **_base_opts(),
                "format": "bestaudio/best",
                "outtmpl": "downloads/%(id)s.%(ext)s",
            }
            x = yt_dlp.YoutubeDL(opts)
            info = x.extract_info(link, False)
            xyz = os.path.join("downloads", f"{info['id']}.{info['ext']}")
            if os.path.exists(xyz):
                return xyz
            x.download([link])
            return xyz

        def video_dl():
            opts = {
                **_base_opts(),
                "format": "(bestvideo[height<=?720][width<=?1280][ext=mp4])+(bestaudio[ext=m4a])",
                "outtmpl": "downloads/%(id)s.%(ext)s",
            }
            x = yt_dlp.YoutubeDL(opts)
            info = x.extract_info(link, False)
            xyz = os.path.join("downloads", f"{info['id']}.{info['ext']}")
            if os.path.exists(xyz):
                return xyz
            x.download([link])
            return xyz

        def song_video_dl():
            opts = {
                **_base_opts(),
                "format": f"{format_id}+140",
                "outtmpl": f"downloads/{title}",
                "prefer_ffmpeg": True,
                "merge_output_format": "mp4",
            }
            yt_dlp.YoutubeDL(opts).download([link])

        def song_audio_dl():
            opts = {
                **_base_opts(),
                "format": format_id,
                "outtmpl": f"downloads/{title}.%(ext)s",
                "prefer_ffmpeg": True,
                "postprocessors": [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "192",
                    }
                ],
            }
            yt_dlp.YoutubeDL(opts).download([link])

        if songvideo:
            await loop.run_in_executor(None, song_video_dl)
            return f"downloads/{title}.mp4"
        elif songaudio:
            await loop.run_in_executor(None, song_audio_dl)
            return f"downloads/{title}.mp3"
        elif video:
            if await is_on_off(1):
                direct = True
                downloaded_file = await loop.run_in_executor(None, video_dl)
            else:
                out, _err = await _run(
                    "yt-dlp",
                    *_cookie_args(),
                    "-g",
                    "-f",
                    "best[height<=?720][width<=?1280]",
                    link,
                )
                if out:
                    downloaded_file = out.split("\n")[0]
                    direct = False
                else:
                    file_size = await check_file_size(link)
                    if not file_size:
                        raise Exception("Could not get the video file size")
                    total_size_mb = file_size / (1024 * 1024)
                    if total_size_mb > 250:
                        raise Exception(
                            f"File size {total_size_mb:.2f} MB exceeds the 250MB limit."
                        )
                    direct = True
                    downloaded_file = await loop.run_in_executor(None, video_dl)
        else:
            direct = True
            downloaded_file = await loop.run_in_executor(None, audio_dl)
        return downloaded_file, direct
