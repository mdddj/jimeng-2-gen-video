from __future__ import annotations

import argparse
import importlib.util
import io
import unittest
from contextlib import redirect_stderr
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "jimeng_video_task.py"
SPEC = importlib.util.spec_from_file_location("jimeng_video_task", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class BuildParserTests(unittest.TestCase):
    def test_submit_accepts_361_frames(self) -> None:
        parser = MODULE.build_parser()
        args = parser.parse_args(["submit", "--prompt", "test", "--frames", "361"])
        self.assertEqual(args.frames, 361)

    def test_submit_rejects_unsupported_frames(self) -> None:
        parser = MODULE.build_parser()
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                parser.parse_args(["submit", "--prompt", "test", "--frames", "181"])


class BuildSubmitBodyTests(unittest.TestCase):
    def test_build_submit_body_includes_361_frames(self) -> None:
        args = argparse.Namespace(
            prompt="镜头缓慢推进",
            image_url=None,
            image_file=None,
            seed=None,
            frames=361,
            aspect_ratio="16:9",
            req_key=MODULE.DEFAULT_REQ_KEY,
            req_json=None,
            content_producer=None,
            producer_id=None,
            content_propagator=None,
            propagate_id=None,
        )

        body = MODULE.build_submit_body(args)

        self.assertEqual(body["frames"], 361)
        self.assertEqual(body["prompt"], "镜头缓慢推进")
        self.assertEqual(body["aspect_ratio"], "16:9")


if __name__ == "__main__":
    unittest.main()
