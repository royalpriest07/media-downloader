#!/usr/bin/env python3
"""Media Downloader: save any online video as MP4, or its audio as MP3.

Paste a link from YouTube, TikTok, Instagram, X/Twitter, Facebook, Vimeo
(1,000+ sites, powered by yt-dlp) or a direct link to a video/audio file.

Open the app window:   python media_downloader.py
Command line:          python media_downloader.py URL [URL ...] [--mp3] [-q 720]
                       [-o FOLDER] [--batch links.txt] [--playlist]
"""
import argparse
import os
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import yt_dlp

APP_NAME = "Media Downloader"
QUALITIES = {"Best": 4320, "1080p": 1080, "720p": 720, "480p": 480, "360p": 360}
DEFAULT_FOLDER = Path.home() / "Downloads"


# ---------- helper programs (ffmpeg joins/converts files, Deno is needed for YouTube) ----------

def _bundled(name):
    """Program packed inside the Windows .exe (PyInstaller unpacks it to sys._MEIPASS)."""
    base = getattr(sys, "_MEIPASS", None)
    for candidate in ([Path(base) / f"{name}.exe", Path(base) / name] if base else []):
        if candidate.exists():
            return str(candidate)
    return None


def find_ffmpeg():
    path = _bundled("ffmpeg") or shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg  # pip install imageio-ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def find_deno():
    path = _bundled("deno") or shutil.which("deno")
    if path:
        return path
    try:
        import deno  # pip install deno
        return deno.find_deno_bin()
    except Exception:
        return None


# ---------- downloading ----------

def build_options(mp3, out_dir, max_height, playlist, ffmpeg, deno):
    opts = {
        "outtmpl": str(Path(out_dir) / "%(title)s.%(ext)s"),
        "windowsfilenames": True,          # strip characters Windows can't save
        "noplaylist": not playlist,
        "quiet": True,
        "no_warnings": True,
        "ffmpeg_location": ffmpeg,
        "js_runtimes": {"deno": {"path": deno} if deno else {}},
    }
    if mp3:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
    elif ffmpeg:
        # Best video+audio up to max_height, preferring MP4/M4A streams, joined into one .mp4
        opts["format"] = "bv*+ba/b"
        opts["format_sort"] = [f"res:{max_height}", "ext:mp4:m4a"]
        opts["merge_output_format"] = "mp4"
        # Re-encodes only files that didn't come out as .mp4 (e.g. WebM-only sources)
        opts["postprocessors"] = [{"key": "FFmpegVideoConvertor", "preferedformat": "mp4"}]
    else:
        # shortcut: without ffmpeg only single-file MP4s work (often 720p max); install ffmpeg for full quality
        opts["format"] = f"b[ext=mp4][height<={max_height}]/b[ext=mp4]/b"
    return opts


def download(urls, mp3=False, out_dir=None, max_height=1080, playlist=False,
             log=print, progress_hook=None):
    """Download every URL; returns how many failed."""
    out_dir = Path(out_dir or DEFAULT_FOLDER).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    ffmpeg, deno = find_ffmpeg(), find_deno()
    if mp3 and not ffmpeg:
        log("MP3 needs ffmpeg. Install it with:  pip install imageio-ffmpeg")
        return len(urls)
    if not ffmpeg:
        log("Note: ffmpeg not found, video quality may be limited (pip install imageio-ffmpeg).")
    if not deno:
        log("Note: Deno not found, YouTube links may fail (pip install deno).")

    opts = build_options(mp3, out_dir, max_height, playlist, ffmpeg, deno)
    if progress_hook:
        opts.update(progress_hooks=[progress_hook], noprogress=True, logger=_Logger(log))

    failed = 0
    with yt_dlp.YoutubeDL(opts) as ydl:
        for url in urls:
            log(f"Downloading {'MP3' if mp3 else 'MP4'}: {url}")
            try:
                ydl.download([url])
                log(f"Done -> saved in {out_dir}")
            except yt_dlp.utils.DownloadError as e:
                failed += 1
                log(f"FAILED: {str(e).removeprefix('ERROR: ')}")
    return failed


class _Logger:
    """Sends yt-dlp's warnings/errors to the app window instead of a console."""
    def __init__(self, log):
        self.log = log

    def debug(self, msg):
        pass

    info = debug

    def warning(self, msg):
        if "JavaScript runtime" in msg or "ffmpeg" in msg.lower():
            self.log(f"Warning: {msg}")

    def error(self, msg):
        pass  # reported once by download() when the DownloadError is raised


def read_batch(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]


# ---------- app window ----------

def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(APP_NAME)
    root.minsize(600, 0)
    events = queue.Queue()  # worker thread -> window

    frm = ttk.Frame(root, padding=16)
    frm.pack(fill="both", expand=True)
    frm.columnconfigure(1, weight=1)

    ttk.Label(frm, text="Paste video link(s), one per line:", font=("Segoe UI", 10, "bold")).grid(
        row=0, column=0, columnspan=2, sticky="w")
    urls_box = tk.Text(frm, height=4, width=70, wrap="none", undo=True)
    urls_box.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(4, 10))
    urls_box.focus_set()

    def paste():
        try:
            text = root.clipboard_get().strip()
        except tk.TclError:
            return
        current = urls_box.get("1.0", "end").strip()
        urls_box.insert("end", ("\n" if current else "") + text)

    ttk.Button(frm, text="Paste link", command=paste).grid(row=0, column=2, sticky="e")

    fmt = tk.StringVar(value="mp4")
    quality = tk.StringVar(value="1080p")
    playlist = tk.BooleanVar(value=False)
    folder = tk.StringVar(value=str(DEFAULT_FOLDER))

    ttk.Label(frm, text="Save as:").grid(row=2, column=0, sticky="w")
    opts_row = ttk.Frame(frm)
    opts_row.grid(row=2, column=1, columnspan=2, sticky="w")
    quality_box = ttk.Combobox(opts_row, textvariable=quality, values=list(QUALITIES),
                               state="readonly", width=7)
    ttk.Radiobutton(opts_row, text="MP4 video", variable=fmt, value="mp4",
                    command=lambda: quality_box.config(state="readonly")).pack(side="left")
    quality_box.pack(side="left", padx=(4, 18))
    ttk.Radiobutton(opts_row, text="MP3 audio", variable=fmt, value="mp3",
                    command=lambda: quality_box.config(state="disabled")).pack(side="left")
    ttk.Checkbutton(opts_row, text="Whole playlist", variable=playlist).pack(side="left", padx=(18, 0))

    ttk.Label(frm, text="Save to:").grid(row=3, column=0, sticky="w", pady=(8, 0))
    ttk.Entry(frm, textvariable=folder).grid(row=3, column=1, sticky="ew", pady=(8, 0))

    def browse():
        chosen = filedialog.askdirectory(initialdir=folder.get())
        if chosen:
            folder.set(chosen)

    ttk.Button(frm, text="Browse...", command=browse).grid(row=3, column=2, sticky="e", padx=(6, 0), pady=(8, 0))

    buttons = ttk.Frame(frm)
    buttons.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(14, 6))
    download_btn = ttk.Button(buttons, text="Download")
    download_btn.pack(side="left")

    def open_folder():
        path = folder.get()
        Path(path).mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(path)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])

    ttk.Button(buttons, text="Open folder", command=open_folder).pack(side="left", padx=8)

    bar = ttk.Progressbar(frm, maximum=100)
    bar.grid(row=5, column=0, columnspan=3, sticky="ew")
    status = tk.StringVar(value="Ready.")
    ttk.Label(frm, textvariable=status).grid(row=6, column=0, columnspan=3, sticky="w", pady=(4, 6))
    log_box = tk.Text(frm, height=8, width=70, state="disabled", wrap="word", bg="#f6f6f6", relief="flat")
    log_box.grid(row=7, column=0, columnspan=3, sticky="nsew")
    frm.rowconfigure(7, weight=1)

    def log_line(msg):
        log_box.config(state="normal")
        log_box.insert("end", msg + "\n")
        log_box.see("end")
        log_box.config(state="disabled")

    def hook(d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            pct = d.get("downloaded_bytes", 0) * 100 / total if total else 0
            speed = d.get("speed")
            text = f"Downloading... {pct:.0f}%" + (f"  ({speed / 1e6:.1f} MB/s)" if speed else "")
            events.put(("progress", pct, text))
        elif d["status"] == "finished":
            events.put(("progress", 100, "Finishing (joining / converting)..."))

    def worker(urls, mp3, out, height, whole_playlist):
        try:
            failed = download(urls, mp3, out, height, whole_playlist,
                              log=lambda m: events.put(("log", m)), progress_hook=hook)
        except Exception as e:  # never leave the window stuck on an unexpected error
            failed = len(urls)
            events.put(("log", f"FAILED: {e}"))
        events.put(("done", len(urls) - failed, failed))

    def start():
        urls = urls_box.get("1.0", "end").split()
        if not urls:
            messagebox.showinfo(APP_NAME, "Paste a video link first.")
            return
        download_btn.state(["disabled"])
        bar["value"] = 0
        status.set("Starting...")
        args = (urls, fmt.get() == "mp3", folder.get(), QUALITIES[quality.get()], playlist.get())
        threading.Thread(target=worker, args=args, daemon=True).start()

    download_btn.config(command=start)

    def poll():
        while not events.empty():
            kind, *data = events.get()
            if kind == "log":
                log_line(data[0])
            elif kind == "progress":
                bar["value"], text = data
                status.set(text)
            elif kind == "done":
                ok, bad = data
                status.set(f"Finished: {ok} saved, {bad} failed.")
                download_btn.state(["!disabled"])
        root.after(100, poll)

    poll()
    root.mainloop()


# ---------- command line ----------

def main():
    if getattr(sys, "frozen", False):  # the .exe is a window-only app
        if sys.argv[1:] == ["--selftest"]:  # used by the GitHub build to check the packed .exe
            from yt_dlp.dependencies import yt_dlp_ejs
            sys.exit(0 if _bundled("ffmpeg") and _bundled("deno") and yt_dlp_ejs else 1)
        for name in ("stdout", "stderr"):
            if getattr(sys, name) is None:
                setattr(sys, name, open(os.devnull, "w"))
        return run_gui()

    p = argparse.ArgumentParser(description="Download video (MP4) or audio (MP3) from a URL. "
                                            "Run with no arguments to open the app window.")
    p.add_argument("urls", nargs="*", help="one or more links")
    p.add_argument("--mp3", action="store_true", help="save audio only as MP3 (default is MP4 video)")
    p.add_argument("-o", "--output", help="folder to save into (default: your Downloads folder)")
    p.add_argument("-q", "--quality", type=int, default=1080, help="max video height, e.g. 480, 720, 1080, 2160")
    p.add_argument("--batch", help="text file with one link per line")
    p.add_argument("--playlist", action="store_true", help="download the whole playlist, not just one video")
    args = p.parse_args()

    urls = list(args.urls) + (read_batch(args.batch) if args.batch else [])
    if not urls:
        try:
            return run_gui()
        except Exception as e:  # e.g. no display / no tkinter on a server
            p.print_help()
            sys.exit(f"\nCould not open the app window ({e}). Pass a URL instead.")

    failed = download(urls, args.mp3, args.output, args.quality, args.playlist)
    print(f"\nFinished: {len(urls) - failed} ok, {failed} failed.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
