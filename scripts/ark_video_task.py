#!/usr/bin/env python3
"""Create and query Ark video generation tasks for Seedance models."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any


DEFAULT_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
TERMINAL_STATUSES = {"succeeded", "failed", "expired"}


def add_bool_arg(parser: argparse.ArgumentParser, name: str, help_text: str) -> None:
    parser.add_argument(
        name,
        choices=["true", "false"],
        help=help_text,
    )


def parse_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    return value == "true"


def require_api_key(cli_value: str | None) -> str:
    api_key = cli_value or os.environ.get("ARK_API_KEY")
    if api_key:
        return api_key
    raise SystemExit("Missing API key. Pass --api-key or set ARK_API_KEY.")


def request_json(
    *,
    method: str,
    url: str,
    api_key: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body = None
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, method=method, data=body, headers=headers)
    try:
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        response_text = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(
            f"HTTP {exc.code} for {method} {url}\n{response_text}"
        ) from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"Request failed for {method} {url}: {exc}") from exc


def append_media(
    content: list[dict[str, Any]],
    *,
    items: list[str],
    content_type: str,
    role: str,
    payload_key: str,
) -> None:
    for item in items:
        content.append(
            {
                "type": content_type,
                "role": role,
                payload_key: {"url": item},
            }
        )


def validate_create_args(args: argparse.Namespace) -> None:
    has_first_last = bool(args.first_frame or args.last_frame)
    has_references = bool(
        args.reference_image or args.reference_video or args.reference_audio
    )

    if args.last_frame and not args.first_frame:
        raise SystemExit("--last-frame requires --first-frame.")
    if has_first_last and has_references:
        raise SystemExit(
            "Do not mix first/last frame mode with reference media mode."
        )
    if args.reference_audio and not (args.reference_image or args.reference_video):
        raise SystemExit(
            "Reference audio cannot be used alone. Add --reference-image or --reference-video."
        )
    if args.duration is not None and args.frames is not None:
        raise SystemExit("Use either --duration or --frames, not both.")
    if args.draft_task_id:
        if args.prompt or has_first_last or has_references:
            raise SystemExit(
                "--draft-task-id cannot be mixed with prompt or direct media inputs."
            )
    elif not (args.prompt or args.first_frame or has_references):
        raise SystemExit(
            "Create mode requires at least one prompt or media input."
        )


def emit_model_warnings(args: argparse.Namespace) -> None:
    model = (args.model or "").lower()
    if "seedance-2-0" not in model:
        return
    warnings: list[str] = []
    if args.service_tier == "flex":
        warnings.append("Seedance 2.0 / 2.0 fast docs say service_tier=flex is unsupported.")
    if args.frames is not None:
        warnings.append("Seedance 2.0 / 2.0 fast docs say frames is unsupported.")
    if parse_bool(args.camera_fixed):
        warnings.append("Seedance 2.0 / 2.0 fast docs say camera_fixed is unsupported.")
    if warnings:
        for warning in warnings:
            print(f"warning: {warning}", file=sys.stderr)


def build_payload(args: argparse.Namespace) -> dict[str, Any]:
    validate_create_args(args)
    emit_model_warnings(args)

    content: list[dict[str, Any]] = []
    if args.prompt:
        content.append({"type": "text", "text": args.prompt})
    if args.first_frame:
        content.append(
            {
                "type": "image_url",
                "role": "first_frame",
                "image_url": {"url": args.first_frame},
            }
        )
    if args.last_frame:
        content.append(
            {
                "type": "image_url",
                "role": "last_frame",
                "image_url": {"url": args.last_frame},
            }
        )

    append_media(
        content,
        items=args.reference_image,
        content_type="image_url",
        role="reference_image",
        payload_key="image_url",
    )
    append_media(
        content,
        items=args.reference_video,
        content_type="video_url",
        role="reference_video",
        payload_key="video_url",
    )
    append_media(
        content,
        items=args.reference_audio,
        content_type="audio_url",
        role="reference_audio",
        payload_key="audio_url",
    )

    if args.draft_task_id:
        content.append(
            {
                "type": "draft_task",
                "draft_task": {"id": args.draft_task_id},
            }
        )

    payload: dict[str, Any] = {
        "model": args.model,
        "content": content,
    }

    optional_fields: dict[str, Any] = {
        "callback_url": args.callback_url,
        "resolution": args.resolution,
        "ratio": args.ratio,
        "duration": args.duration,
        "frames": args.frames,
        "seed": args.seed,
        "service_tier": args.service_tier,
        "execution_expires_after": args.execution_expires_after,
        "safety_identifier": args.safety_identifier,
        "return_last_frame": parse_bool(args.return_last_frame),
        "generate_audio": parse_bool(args.generate_audio),
        "camera_fixed": parse_bool(args.camera_fixed),
        "watermark": parse_bool(args.watermark),
        "draft": parse_bool(args.draft),
    }
    for key, value in optional_fields.items():
        if value is not None:
            payload[key] = value

    if parse_bool(args.web_search):
        payload["tools"] = [{"type": "web_search"}]

    return payload


def print_json(data: dict[str, Any]) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))


def summarize_status(data: dict[str, Any]) -> None:
    status = data.get("status")
    task_id = data.get("id")
    video_url = None
    content = data.get("content")
    if isinstance(content, dict):
        video_url = content.get("video_url")
    print(f"task_id={task_id} status={status}")
    if video_url:
        print(f"video_url={video_url}")


def create_task(args: argparse.Namespace) -> int:
    payload = build_payload(args)
    if args.dry_run:
        print_json(payload)
        return 0

    api_key = require_api_key(args.api_key)
    url = f"{args.base_url.rstrip('/')}/contents/generations/tasks"
    response = request_json(method="POST", url=url, api_key=api_key, payload=payload)
    print_json(response)

    if not args.wait:
        return 0

    task_id = response.get("id")
    if not task_id:
        raise SystemExit("Create response did not include task id.")

    while True:
        time.sleep(args.poll_interval)
        query = argparse.Namespace(
            api_key=args.api_key,
            base_url=args.base_url,
            task_id=task_id,
            pretty=False,
        )
        data = get_task(query, return_data=True)
        summarize_status(data)
        status = data.get("status")
        if status in TERMINAL_STATUSES:
            return 0 if status == "succeeded" else 2


def get_task(args: argparse.Namespace, return_data: bool = False) -> dict[str, Any] | int:
    api_key = require_api_key(args.api_key)
    url = f"{args.base_url.rstrip('/')}/contents/generations/tasks/{args.task_id}"
    response = request_json(method="GET", url=url, api_key=api_key)
    if return_data:
        return response
    if args.pretty:
        print_json(response)
    else:
        summarize_status(response)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create and query Ark Seedance video generation tasks."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create", help="Create a video generation task.")
    create.add_argument("--api-key", help="Ark API key. Defaults to ARK_API_KEY.")
    create.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Ark base URL.")
    create.add_argument("--model", required=True, help="Model ID or Endpoint ID.")
    create.add_argument("--prompt", help="Text prompt.")
    create.add_argument("--first-frame", help="First frame image URL / data URI / asset id.")
    create.add_argument("--last-frame", help="Last frame image URL / data URI / asset id.")
    create.add_argument(
        "--reference-image",
        action="append",
        default=[],
        help="Reference image URL / data URI / asset id. Repeatable.",
    )
    create.add_argument(
        "--reference-video",
        action="append",
        default=[],
        help="Reference video URL / asset id. Repeatable.",
    )
    create.add_argument(
        "--reference-audio",
        action="append",
        default=[],
        help="Reference audio URL / data URI / asset id. Repeatable.",
    )
    create.add_argument("--draft-task-id", help="Draft task id for final video generation.")
    create.add_argument("--callback-url", help="Webhook callback URL.")
    create.add_argument("--resolution", choices=["480p", "720p", "1080p"])
    create.add_argument(
        "--ratio",
        choices=["16:9", "4:3", "1:1", "3:4", "9:16", "21:9", "adaptive"],
    )
    create.add_argument("--duration", type=int, help="Video duration in seconds.")
    create.add_argument("--frames", type=int, help="Video frame count.")
    create.add_argument("--seed", type=int, help="Seed integer.")
    create.add_argument("--service-tier", choices=["default", "flex"])
    create.add_argument(
        "--execution-expires-after",
        type=int,
        help="Task expiration threshold in seconds.",
    )
    create.add_argument("--safety-identifier", help="End user identifier for safety.")
    add_bool_arg(create, "--return-last-frame", "Whether to return the last frame.")
    add_bool_arg(create, "--generate-audio", "Whether to generate synchronized audio.")
    add_bool_arg(create, "--camera-fixed", "Whether to request a fixed camera.")
    add_bool_arg(create, "--watermark", "Whether to include a watermark.")
    add_bool_arg(create, "--draft", "Whether to create a draft video.")
    add_bool_arg(create, "--web-search", "Whether to enable the web_search tool.")
    create.add_argument("--dry-run", action="store_true", help="Print JSON without sending.")
    create.add_argument("--wait", action="store_true", help="Poll until task completion.")
    create.add_argument(
        "--poll-interval",
        type=int,
        default=30,
        help="Polling interval in seconds when --wait is enabled.",
    )
    create.set_defaults(func=create_task)

    get = subparsers.add_parser("get", help="Query a video generation task.")
    get.add_argument("task_id", help="Task id to query.")
    get.add_argument("--api-key", help="Ark API key. Defaults to ARK_API_KEY.")
    get.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Ark base URL.")
    get.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print the full JSON response instead of a short summary.",
    )
    get.set_defaults(func=get_task)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    result = args.func(args)
    if isinstance(result, int):
        return result
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
