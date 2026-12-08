# What was fixed

## Startup-breaking bugs
- `platforms/Youtube.py` was corrupted (two versions pasted together: syntax error, duplicate methods,
  missing imports, missing `check_file_size`). Rewritten cleanly; cookies are now optional and the
  shell-command injection in `playlist()` is gone (no shell is used).
- `plugins/Kira/news.py`: indentation error.
- `requirements.txt` pinned `pytgcalls==3.0.0.dev24`, but the code uses the classic py-tgcalls API
  (`StreamType`, `AudioPiped`, `join_group_call`) -> ImportError on start. Now `py-tgcalls==0.9.7`.
- Missing packages added: heroku3, spotipy, gTTS, emojis, gpytranslate, pykeyboard, lexica-api,
  search-engine-parser, pymongo. Invalid bare-URL line removed.
- `plugins/play/pornplay.py` imported itself (circular import) and is an adult-site scraper: removed.

## Runtime bugs (NameError / wrong API)
figlet.py, callback.py, help.py, group.py (broken Telethon-style duplicate of /tg removed),
wallp.py, whisper.py, daxx_ban.py, decorators/language.py, yumidb.py, thumbnails.py.

## Security
- `cookies/TechX.txt` held real logged-in Google/YouTube session cookies: deleted + git-ignored.
  Treat them as leaked (if they were yours: sign out of all sessions / change the Google password).
- Hardcoded Spotify client secret and Google API key removed (now env vars). Rotate the Spotify secret.
- `whisper.py` let a hardcoded user id (6691393517) read anyone's whispers: removed.
- Auto-update defaulted to a third-party repo and could overwrite your code on first boot: now OFF
  unless you set `UPSTREAM_REPO`.
- Owner-only commands were tied to a hardcoded id; now use `OWNER_ID` (set it in env).

## Hosting
- Health web server added (used only when `PORT` is set) so Render web services stay up.
- Dockerfile: added git, PYTHONUNBUFFERED. Deploy on Render with the **Docker** runtime (needs ffmpeg + Node.js).
