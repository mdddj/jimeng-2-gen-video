from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "jimeng_video_download.py"
SPEC = importlib.util.spec_from_file_location("jimeng_video_download", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload
        self._offset = 0

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            size = len(self._payload) - self._offset
        start = self._offset
        end = min(len(self._payload), start + size)
        self._offset = end
        return self._payload[start:end]


class ExtractVideoUrlTests(unittest.TestCase):
    def test_accepts_raw_url(self) -> None:
        url = "https://example.com/video.mp4"
        self.assertEqual(MODULE.extract_video_url(url), url)

    def test_extracts_url_from_video_url_line(self) -> None:
        line = "video_url=https://example.com/video.mp4?token=123"
        self.assertEqual(
            MODULE.extract_video_url(line),
            "https://example.com/video.mp4?token=123",
        )

    def test_extracts_url_from_task_log_text(self) -> None:
        text = """
code=10000 message=Success
status=done
video_url=https://example.com/generated.mp4?token=abc
"""
        self.assertEqual(
            MODULE.extract_video_url(text),
            "https://example.com/generated.mp4?token=abc",
        )


class ResolveOutputPathTests(unittest.TestCase):
    def test_prefers_explicit_output(self) -> None:
        namespace = MODULE.argparse.Namespace(
            output="~/Downloads/custom.mp4",
            dir="/tmp/ignored",
        )
        self.assertEqual(
            MODULE.resolve_output_path(namespace),
            Path("~/Downloads/custom.mp4").expanduser(),
        )

    def test_default_path_uses_mp4_suffix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            namespace = MODULE.argparse.Namespace(output=None, dir=tmp_dir)
            output_path = MODULE.resolve_output_path(namespace)
            self.assertEqual(output_path.parent, Path(tmp_dir))
            self.assertEqual(output_path.suffix, ".mp4")
            self.assertTrue(output_path.name.startswith("jimeng-video-"))


class DownloadVideoTests(unittest.TestCase):
    def test_download_video_writes_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = Path(tmp_dir) / "result.mp4"
            payload = b"fake-video-content"
            with mock.patch.object(
                MODULE.urllib.request,
                "urlopen",
                return_value=FakeResponse(payload),
            ):
                total = MODULE.download_video("https://example.com/video.mp4", target, timeout=30)

            self.assertEqual(total, len(payload))
            self.assertEqual(target.read_bytes(), payload)


if __name__ == "__main__":
    unittest.main()
