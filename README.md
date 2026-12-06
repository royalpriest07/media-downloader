# Media Downloader

Save any online video as **MP4**, or just its audio as **MP3**.
Paste a link from YouTube, TikTok, Instagram, X (Twitter), Facebook, Vimeo and 1,000+ other sites, or a direct link to a video file, then click **Download**.

![Media Downloader window](screenshot.png)

## Download for Windows (no install needed)

1. Download **[MediaDownloader.exe](https://github.com/royalpriest07/media-downloader/releases/latest/download/MediaDownloader.exe)**.
2. Double-click it. Windows may say *"Windows protected your PC"* because the app isn't code-signed: click **More info**, then **Run anyway**.
3. Paste a link, pick **MP4 video** (and a quality) or **MP3 audio**, then click **Download**.

Files are saved to your **Downloads** folder (change it with **Browse...**, open it with **Open folder**).
You can paste several links at once, one per line. Tick **Whole playlist** to download every video in a playlist link.

Everything the app needs (yt-dlp, ffmpeg and Deno) is packed inside the `.exe`, so it can take a few seconds to open.

## Run with Python (Windows, Mac, Linux)

```
pip install -r requirements.txt
python media_downloader.py
```

That opens the same window. You can also use it from the command line:

```
python media_downloader.py "URL"                      # MP4 video, up to 1080p
python media_downloader.py "URL" --mp3                # MP3 audio (192 kbps)
python media_downloader.py "URL" -q 720               # limit video to 720p
python media_downloader.py "URL1" "URL2" -o D:\Clips  # several links, custom folder
python media_downloader.py --batch links.txt --mp3    # one link per line in a text file
python media_downloader.py "PLAYLIST_URL" --playlist  # whole playlist
```

## If a link stops working

Websites change all the time. The app is rebuilt every month with the newest version of [yt-dlp](https://github.com/yt-dlp/yt-dlp):

- **App users:** download the latest `MediaDownloader.exe` from the link above.
- **Python users:** run `pip install -U -r requirements.txt`.

Private videos and posts that need you to be signed in are not supported.

## Use it responsibly

Only download videos you own, that are free to reuse (for example Creative Commons), or that you have permission to download.
Many sites' terms of service, including YouTube's, don't allow downloading other people's videos.

## How it's built

- [`media_downloader.py`](media_downloader.py) is the whole app (window + command line), built on [yt-dlp](https://github.com/yt-dlp/yt-dlp).
- [ffmpeg](https://ffmpeg.org) joins video and audio and converts to MP3; [Deno](https://deno.com) is what yt-dlp uses to read YouTube's player.
- A [GitHub Actions workflow](.github/workflows/build.yml) builds `MediaDownloader.exe` on every code change and once a month, checks it, and publishes it under [Releases](https://github.com/royalpriest07/media-downloader/releases).

## License

This app is released under the [MIT License](LICENSE). The bundled tools keep their own licenses: yt-dlp (Unlicense), ffmpeg (LGPL/GPL, source at ffmpeg.org) and Deno (MIT).
