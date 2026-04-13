#!/usr/bin/env python3
"""Download a generated Jimeng video from a video_url to a local file."""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


DEFAULT_DOWNLOAD_DIR = Path.home() / ".openclaw" / "media" / "outbound"
URL_PATTERN = re.compile(r"https?://\S+")


def read_source_text(source: str | None) -> str:
    if source in (None, "-"):
        if sys.stdin.isatty():
            raise SystemExit("Pass a video URL, a log file path, or pipe the task output via stdin.")
        return sys.stdin.read()

    parsed = urllib.parse.urlparse(source)
    if parsed.scheme in {"http", "https"}:
        return source

    path = Path(source).expanduser()
    if path.exists() and path.is_file():
        return path.read_text(encoding="utf-8")

    return source


def extract_video_url(source_text: str) -> str:
    text = source_text.strip()
    if not text:
        raise SystemExit("No input provided.")

    parsed = urllib.parse.urlparse(text)
    if parsed.scheme in {"http", "https"}:
        return text

    if "video_url=" in text:
        text = text.split("video_url=", 1)[1]

    match = URL_PATTERN.search(text)
    if not match:
        raise SystemExit("Could not find a video URL in the provided input.")
    return match.group(0).rstrip(")]}>,\"'")


def default_output_path(download_dir: Path) -> Path:
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    return download_dir / f"jimeng-video-{timestamp}.mp4"


def resolve_output_path(args: argparse.Namespace) -> Path:
    if args.output:
        return Path(args.output).expanduser()
    return default_output_path(Path(args.dir).expanduser())


def download_video(url: str, output_path: Path, timeout: int) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "jimeng-video-download/1.0"})

    total = 0
    with urllib.request.urlopen(request, timeout=timeout) as response:
        with output_path.open("wb") as handle:
            while True:
                chunk = response.read(1024 * 256)
                if not chunk:
                    break
                handle.write(chunk)
                total += len(chunk)
    return total


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Download a Jimeng video to a local file. "
            "The input can be a raw URL, a video_url=... line, a log file path, or stdin."
        )
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="Raw URL, a video_url=... line, a task log file path, or '-' to read stdin.",
    )
    parser.add_argument(
        "--dir",
        default=str(DEFAULT_DOWNLOAD_DIR),
        help="Download directory when --output is not provided.",
    )
    parser.add_argument("--output", help="Explicit output file path.")
    parser.add_argument("--timeout", type=int, default=300, help="Download timeout in seconds.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite the target file if it exists.")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    source_text = read_source_text(args.source)
    url = extract_video_url(source_text)
    output_path = resolve_output_path(args)

    if output_path.exists() and not args.overwrite:
        raise SystemExit(
            f"Refusing to overwrite existing file: {output_path}. "
            "Pass --overwrite or choose another --output path."
        )

    try:
        total = download_video(url, output_path, args.timeout)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"HTTP {exc.code} while downloading video\n{exc.read().decode('utf-8', errors='replace')}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"Failed to download video: {exc}") from exc

    print(f"saved_to={output_path}")
    print(f"bytes={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
