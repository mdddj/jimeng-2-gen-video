#!/usr/bin/env python3
"""Concatenate multiple local video segments into one MP4 via ffmpeg."""

from __future__ import annotations

import argparse
import datetime as dt
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path


DEFAULT_OUTPUT_DIR = Path.home() / ".openclaw" / "media" / "outbound"


def default_output_path(output_dir: Path) -> Path:
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    return output_dir / f"jimeng-video-merged-{timestamp}.mp4"


def validate_inputs(inputs: list[str]) -> list[Path]:
    if len(inputs) < 2:
        raise SystemExit("Pass at least 2 input video files.")

    paths = [Path(item).expanduser() for item in inputs]
    missing = [str(path) for path in paths if not path.exists() or not path.is_file()]
    if missing:
        raise SystemExit(f"Input files not found: {', '.join(missing)}")
    return paths


def resolve_output_path(args: argparse.Namespace) -> Path:
    if args.output:
        return Path(args.output).expanduser()
    return default_output_path(Path(args.dir).expanduser())


def ffmpeg_bin() -> str:
    binary = shutil.which("ffmpeg")
    if not binary:
        raise SystemExit("ffmpeg is not installed or not found in PATH.")
    return binary


def write_concat_list(paths: list[Path], list_path: Path) -> None:
    list_path.parent.mkdir(parents=True, exist_ok=True)
    with list_path.open("w", encoding="utf-8") as handle:
        for path in paths:
            handle.write(f"file {shlex.quote(str(path.resolve()))}\n")


def build_command(ffmpeg: str, list_path: Path, output_path: Path, overwrite: bool, stream_copy: bool) -> list[str]:
    command = [
        ffmpeg,
        "-hide_banner",
        "-y" if overwrite else "-n",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_path),
    ]
    if stream_copy:
        command.extend(["-c", "copy"])
    else:
        command.extend(["-c:v", "libx264", "-c:a", "aac"])
    command.append(str(output_path))
    return command


def run_concat(command: list[str], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(command, check=True)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"ffmpeg failed with exit code {exc.returncode}.") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Concatenate multiple local video segments with ffmpeg. "
            "Useful for merging 5s and 10s Jimeng outputs into a 15s final video."
        )
    )
    parser.add_argument("inputs", nargs="+", help="Input video files in playback order.")
    parser.add_argument(
        "--dir",
        default=str(DEFAULT_OUTPUT_DIR),
        help="Output directory when --output is not provided.",
    )
    parser.add_argument("--output", help="Explicit output file path.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite the target file if it exists.")
    parser.add_argument(
        "--copy",
        action="store_true",
        help="Use stream copy instead of re-encoding. Only works when inputs are fully compatible.",
    )
    parser.add_argument(
        "--keep-list",
        help="Write the ffmpeg concat list to this path and keep it after the merge.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    inputs = validate_inputs(args.inputs)
    output_path = resolve_output_path(args)

    if output_path.exists() and not args.overwrite:
        raise SystemExit(
            f"Refusing to overwrite existing file: {output_path}. "
            "Pass --overwrite or choose another --output path."
        )

    ffmpeg = ffmpeg_bin()

    if args.keep_list:
        list_path = Path(args.keep_list).expanduser()
        write_concat_list(inputs, list_path)
        command = build_command(ffmpeg, list_path, output_path, args.overwrite, args.copy)
        run_concat(command, output_path)
    else:
        with tempfile.TemporaryDirectory(prefix="jimeng-concat-") as tmp_dir:
            list_path = Path(tmp_dir) / "concat.txt"
            write_concat_list(inputs, list_path)
            command = build_command(ffmpeg, list_path, output_path, args.overwrite, args.copy)
            run_concat(command, output_path)

    print(f"saved_to={output_path}")
    print(f"segments={len(inputs)}")
    print(f"mode={'copy' if args.copy else 'reencode'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
