#!/usr/bin/env python3
"""Submit and query Jimeng Video 3.0 Pro tasks via Volcengine Visual OpenAPI."""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import jimeng_video_concat as concat_helper
import jimeng_video_download as download_helper


BASE_URL = "https://visual.volcengineapi.com"
REGION = "cn-north-1"
SERVICE = "cv"
VERSION = "2022-08-31"
SUBMIT_ACTION = "CVSync2AsyncSubmitTask"
GET_ACTION = "CVSync2AsyncGetResult"
DEFAULT_REQ_KEY = "jimeng_ti2v_v30_pro"
FRAME_CHOICES = (121, 241)
FIVE_SECONDS_FRAMES = 121
TEN_SECONDS_FRAMES = 241
IN_PROGRESS = {"in_queue", "generating"}
TERMINAL = {"done", "not_found", "expired"}
AK_ENV_KEYS = (
    "VOLC_ACCESS_KEY_ID",
    "ACCESS_KEY_ID",
    "VOLCENGINE_ACCESS_KEY_ID",
    "VOLCENGINE_ACCESS_KEY",
)
SK_ENV_KEYS = (
    "VOLC_SECRET_ACCESS_KEY",
    "SECRET_ACCESS_KEY",
    "VOLCENGINE_SECRET_ACCESS_KEY",
    "VOLCENGINE_SECRET_KEY",
)
TOKEN_ENV_KEYS = (
    "VOLC_SESSION_TOKEN",
    "SESSION_TOKEN",
    "VOLCENGINE_SESSION_TOKEN",
)


def first_env(keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = os.environ.get(key)
        if value:
            return value
    return None


def load_credentials(args: argparse.Namespace) -> tuple[str, str, str | None]:
    access_key_id = args.access_key_id or first_env(AK_ENV_KEYS)
    secret_access_key = args.secret_access_key or first_env(SK_ENV_KEYS)
    session_token = args.session_token or first_env(TOKEN_ENV_KEYS)
    if access_key_id and secret_access_key:
        return access_key_id, secret_access_key, session_token
    raise SystemExit(
        "Missing credentials. Pass --access-key-id/--secret-access-key or set "
        "VOLC_ACCESS_KEY_ID and VOLC_SECRET_ACCESS_KEY."
    )


def sha256_hex(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def hmac_sha256(key: bytes, message: str) -> bytes:
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).digest()


def encode_query(params: dict[str, str]) -> str:
    pairs = []
    for key in sorted(params):
        value = params[key]
        pairs.append(
            f"{urllib.parse.quote(str(key), safe='-_.~')}="
            f"{urllib.parse.quote(str(value), safe='-_.~')}"
        )
    return "&".join(pairs)


def normalize_header_value(value: str) -> str:
    return " ".join(value.strip().split())


def build_canonical_headers(headers: dict[str, str]) -> tuple[str, str]:
    lowered = {key.lower(): normalize_header_value(value) for key, value in headers.items()}
    names = sorted(lowered)
    canonical = "".join(f"{name}:{lowered[name]}\n" for name in names)
    signed_headers = ";".join(names)
    return canonical, signed_headers


def sign_request(
    *,
    access_key_id: str,
    secret_access_key: str,
    session_token: str | None,
    method: str,
    base_url: str,
    query_params: dict[str, str],
    body_bytes: bytes,
) -> tuple[str, dict[str, str]]:
    parsed = urllib.parse.urlparse(base_url)
    host = parsed.netloc
    canonical_uri = parsed.path or "/"
    x_date = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    short_date = x_date[:8]
    payload_hash = sha256_hex(body_bytes)

    headers = {
        "Content-Type": "application/json",
        "Host": host,
        "X-Date": x_date,
        "X-Content-Sha256": payload_hash,
    }
    if session_token:
        headers["X-Security-Token"] = session_token

    canonical_headers, signed_headers = build_canonical_headers(headers)
    canonical_request = "\n".join(
        [
            method,
            canonical_uri,
            encode_query(query_params),
            canonical_headers,
            signed_headers,
            payload_hash,
        ]
    )
    credential_scope = f"{short_date}/{REGION}/{SERVICE}/request"
    string_to_sign = "\n".join(
        [
            "HMAC-SHA256",
            x_date,
            credential_scope,
            sha256_hex(canonical_request.encode("utf-8")),
        ]
    )

    k_date = hmac_sha256(secret_access_key.encode("utf-8"), short_date)
    k_region = hmac.new(k_date, REGION.encode("utf-8"), hashlib.sha256).digest()
    k_service = hmac.new(k_region, SERVICE.encode("utf-8"), hashlib.sha256).digest()
    k_signing = hmac.new(k_service, b"request", hashlib.sha256).digest()
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    headers["Authorization"] = (
        f"HMAC-SHA256 Credential={access_key_id}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )

    url = f"{parsed.scheme}://{host}{canonical_uri}?{encode_query(query_params)}"
    return url, headers


def request_json(
    *,
    access_key_id: str,
    secret_access_key: str,
    session_token: str | None,
    action: str,
    body: dict[str, Any],
    base_url: str,
) -> dict[str, Any]:
    query_params = {"Action": action, "Version": VERSION}
    body_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    url, headers = sign_request(
        access_key_id=access_key_id,
        secret_access_key=secret_access_key,
        session_token=session_token,
        method="POST",
        base_url=base_url,
        query_params=query_params,
        body_bytes=body_bytes,
    )
    request = urllib.request.Request(url, method="POST", data=body_bytes, headers=headers)
    try:
        with urllib.request.urlopen(request) as response:
            payload = response.read().decode("utf-8")
            return json.loads(payload)
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"HTTP {exc.code} {action}\n{text}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"Request failed for {action}: {exc}") from exc


def build_req_json(args: argparse.Namespace) -> str | None:
    if args.req_json and any(
        [
            args.content_producer,
            args.producer_id,
            args.content_propagator,
            args.propagate_id,
        ]
    ):
        raise SystemExit("Use either --req-json or the AIGC meta fields, not both.")
    if args.req_json:
        return args.req_json

    values = {
        "content_producer": args.content_producer,
        "producer_id": args.producer_id,
        "content_propagator": args.content_propagator,
        "propagate_id": args.propagate_id,
    }
    if not any(values.values()):
        return None

    missing = [key for key, value in values.items() if not value]
    if missing:
        raise SystemExit(f"Missing AIGC meta fields: {', '.join(missing)}")
    return json.dumps({"aigc_meta": values}, ensure_ascii=False)


def read_image_as_base64(path: str) -> str:
    with open(path, "rb") as handle:
        payload = handle.read()
    return base64.b64encode(payload).decode("utf-8")


def validate_submit_args(args: argparse.Namespace) -> None:
    if args.image_url and args.image_file:
        raise SystemExit("Use either --image-url or --image-file, not both.")
    if not args.prompt and not args.image_url and not args.image_file:
        raise SystemExit("Submit requires --prompt or one image input.")
    if (args.image_url or args.image_file) and args.aspect_ratio:
        print(
            "warning: aspect_ratio only takes effect in text-to-video according to the docs.",
            file=sys.stderr,
        )


def build_submit_body(args: argparse.Namespace) -> dict[str, Any]:
    validate_submit_args(args)
    body: dict[str, Any] = {"req_key": args.req_key}
    if args.prompt:
        body["prompt"] = args.prompt
    if args.image_url:
        body["image_urls"] = [args.image_url]
    if args.image_file:
        body["binary_data_base64"] = [read_image_as_base64(args.image_file)]
    if args.seed is not None:
        body["seed"] = args.seed
    if args.frames is not None:
        body["frames"] = args.frames
    if args.aspect_ratio:
        body["aspect_ratio"] = args.aspect_ratio
    req_json = build_req_json(args)
    if req_json:
        body["req_json"] = req_json
    return body


def build_get_body(args: argparse.Namespace) -> dict[str, Any]:
    body: dict[str, Any] = {
        "req_key": args.req_key,
        "task_id": args.task_id,
    }
    req_json = build_req_json(args)
    if req_json:
        body["req_json"] = req_json
    return body


def print_json(data: dict[str, Any]) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))


def print_dry_run(action: str, body: dict[str, Any]) -> None:
    query = {"Action": action, "Version": VERSION}
    print_json(
        {
            "base_url": BASE_URL,
            "query": query,
            "body": body,
        }
    )


def summarize_submit(response: dict[str, Any]) -> None:
    code = response.get("code")
    message = response.get("message")
    request_id = response.get("request_id")
    task_id = response.get("data", {}).get("task_id") if isinstance(response.get("data"), dict) else None
    print(f"code={code} message={message} request_id={request_id}")
    if task_id:
        print(f"task_id={task_id}")


def summarize_get(response: dict[str, Any]) -> None:
    code = response.get("code")
    message = response.get("message")
    request_id = response.get("request_id")
    data = response.get("data") if isinstance(response.get("data"), dict) else {}
    status = data.get("status")
    video_url = data.get("video_url")
    print(f"code={code} message={message} request_id={request_id}")
    if status:
        print(f"status={status}")
    if video_url:
        print(f"video_url={video_url}")


def is_query_success(response: dict[str, Any]) -> bool:
    if response.get("code") != 10000:
        return False
    data = response.get("data")
    return isinstance(data, dict) and data.get("status") == "done" and bool(data.get("video_url"))


def query_exit_code(response: dict[str, Any]) -> int:
    if response.get("code") != 10000:
        return 2
    data = response.get("data")
    if not isinstance(data, dict):
        return 2
    status = data.get("status")
    if status in IN_PROGRESS:
        return 0
    if is_query_success(response):
        return 0
    if status in TERMINAL:
        return 2
    return 2


def frames_to_seconds(frames: int) -> int:
    return (frames - 1) // 24


def resolve_make_15s_frames(mode: str) -> tuple[int, ...]:
    if mode in {"auto", "5+10"}:
        return (FIVE_SECONDS_FRAMES, TEN_SECONDS_FRAMES)
    if mode == "5+5+5":
        return (FIVE_SECONDS_FRAMES, FIVE_SECONDS_FRAMES, FIVE_SECONDS_FRAMES)
    raise SystemExit(f"Unsupported 15s mode: {mode}")


def stage_instruction(index: int, total: int) -> str:
    if index == 1:
        return "作为开场段，先建立主体、场景和镜头起势。"
    if index == total:
        return "作为结尾段，承接上一段动作并稳定收束，不要突然切镜或换场景。"
    return "作为中间段，承接上一段结尾动作和镜头方向，自然延续。"


def build_segment_prompt(base_prompt: str, *, index: int, total: int) -> str:
    prefix = (
        f"这是同一个连续长视频的第 {index}/{total} 段。"
        "保持与其他片段完全一致的主体、服装、发型、道具、场景、光线、色调、景别和镜头运动方向。"
        "不要切换到新场景，不要突然改变人物外观。"
    )
    return f"{prefix}{stage_instruction(index, total)} {base_prompt}".strip()


def make_segment_submit_args(
    source_args: argparse.Namespace,
    *,
    prompt: str,
    frames: int,
    include_image: bool,
) -> argparse.Namespace:
    return argparse.Namespace(
        prompt=prompt,
        image_url=source_args.image_url if include_image else None,
        image_file=source_args.image_file if include_image else None,
        seed=source_args.seed,
        frames=frames,
        aspect_ratio=source_args.aspect_ratio,
        req_key=source_args.req_key,
        req_json=source_args.req_json,
        content_producer=source_args.content_producer,
        producer_id=source_args.producer_id,
        content_propagator=source_args.content_propagator,
        propagate_id=source_args.propagate_id,
    )


def submit_task_request(
    *,
    access_key_id: str,
    secret_access_key: str,
    session_token: str | None,
    base_url: str,
    body: dict[str, Any],
) -> dict[str, Any]:
    return request_json(
        access_key_id=access_key_id,
        secret_access_key=secret_access_key,
        session_token=session_token,
        action=SUBMIT_ACTION,
        body=body,
        base_url=base_url,
    )


def get_task_result(
    *,
    access_key_id: str,
    secret_access_key: str,
    session_token: str | None,
    base_url: str,
    req_key: str,
    task_id: str,
    req_json: str | None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"req_key": req_key, "task_id": task_id}
    if req_json:
        body["req_json"] = req_json
    return request_json(
        access_key_id=access_key_id,
        secret_access_key=secret_access_key,
        session_token=session_token,
        action=GET_ACTION,
        body=body,
        base_url=base_url,
    )


def wait_for_task_success(
    *,
    access_key_id: str,
    secret_access_key: str,
    session_token: str | None,
    base_url: str,
    req_key: str,
    task_id: str,
    req_json: str | None,
    poll_interval: int,
    segment_index: int,
) -> dict[str, Any]:
    while True:
        response = get_task_result(
            access_key_id=access_key_id,
            secret_access_key=secret_access_key,
            session_token=session_token,
            base_url=base_url,
            req_key=req_key,
            task_id=task_id,
            req_json=req_json,
        )
        data = response.get("data") if isinstance(response.get("data"), dict) else {}
        status = data.get("status")
        code = response.get("code")
        message = response.get("message")
        print(f"segment_{segment_index}_status={status} code={code} message={message}")
        if is_query_success(response):
            return response
        if code != 10000:
            raise SystemExit(
                f"Segment {segment_index} query failed: code={code} message={message}"
            )
        if status in IN_PROGRESS:
            time.sleep(poll_interval)
            continue
        raise SystemExit(
            f"Segment {segment_index} did not complete successfully: "
            f"status={status} code={code} message={message}"
        )


def resolve_segment_output_path(workdir: Path, segment_index: int) -> Path:
    return workdir / f"segment-{segment_index:02d}.mp4"


def resolve_workdir(args: argparse.Namespace) -> tuple[Path, bool]:
    if args.workdir:
        path = Path(args.workdir).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path, False
    path = Path(tempfile.mkdtemp(prefix="jimeng-15s-"))
    return path, True


def resolve_final_output_path(args: argparse.Namespace) -> Path:
    if args.output:
        return Path(args.output).expanduser()
    return concat_helper.default_output_path(Path(args.dir).expanduser())


def print_make_15s_dry_run(args: argparse.Namespace, segment_bodies: list[dict[str, Any]], output_path: Path) -> None:
    plan = {
        "mode": "5+10" if args.mode == "auto" else args.mode,
        "segments": [
            {
                "segment": index,
                "seconds": frames_to_seconds(body["frames"]),
                "body": body,
            }
            for index, body in enumerate(segment_bodies, start=1)
        ],
        "merge_output": str(output_path),
    }
    print_json(plan)


def make_15s_command(args: argparse.Namespace) -> int:
    frames_plan = resolve_make_15s_frames(args.mode)
    output_path = resolve_final_output_path(args)
    shared_req_json = build_req_json(args)

    segment_bodies: list[dict[str, Any]] = []
    for index, frames in enumerate(frames_plan, start=1):
        segment_prompt = build_segment_prompt(args.prompt, index=index, total=len(frames_plan))
        submit_args = make_segment_submit_args(
            args,
            prompt=segment_prompt,
            frames=frames,
            include_image=(index == 1 or args.reuse_image),
        )
        segment_bodies.append(build_submit_body(submit_args))

    if args.dry_run:
        print_make_15s_dry_run(args, segment_bodies, output_path)
        return 0

    if output_path.exists() and not args.overwrite:
        raise SystemExit(
            f"Refusing to overwrite existing file: {output_path}. "
            "Pass --overwrite or choose another --output path."
        )

    access_key_id, secret_access_key, session_token = load_credentials(args)
    workdir, cleanup_workdir = resolve_workdir(args)
    success = False
    print(f"plan={'5+10' if args.mode == 'auto' else args.mode}")
    print(f"workdir={workdir}")

    segment_paths: list[Path] = []
    try:
        for index, body in enumerate(segment_bodies, start=1):
            print(
                f"segment_{index}_submit=started "
                f"seconds={frames_to_seconds(body['frames'])} frames={body['frames']}"
            )
            response = submit_task_request(
                access_key_id=access_key_id,
                secret_access_key=secret_access_key,
                session_token=session_token,
                base_url=args.base_url,
                body=body,
            )
            code = response.get("code")
            message = response.get("message")
            data = response.get("data") if isinstance(response.get("data"), dict) else {}
            task_id = data.get("task_id")
            if code != 10000 or not task_id:
                raise SystemExit(
                    f"Segment {index} submit failed: code={code} message={message}"
                )
            print(f"segment_{index}_task_id={task_id}")
            response = wait_for_task_success(
                access_key_id=access_key_id,
                secret_access_key=secret_access_key,
                session_token=session_token,
                base_url=args.base_url,
                req_key=args.req_key,
                task_id=task_id,
                req_json=shared_req_json,
                poll_interval=args.poll_interval,
                segment_index=index,
            )
            result_data = response.get("data") if isinstance(response.get("data"), dict) else {}
            video_url = result_data.get("video_url")
            if not video_url:
                raise SystemExit(f"Segment {index} completed without video_url.")
            segment_path = resolve_segment_output_path(workdir, index)
            bytes_downloaded = download_helper.download_video(video_url, segment_path, args.download_timeout)
            print(f"segment_{index}_saved_to={segment_path}")
            print(f"segment_{index}_bytes={bytes_downloaded}")
            segment_paths.append(segment_path)

        list_path = workdir / "concat.txt"
        concat_helper.write_concat_list(segment_paths, list_path)
        command = concat_helper.build_command(
            concat_helper.ffmpeg_bin(),
            list_path,
            output_path,
            args.overwrite,
            args.copy,
        )
        concat_helper.run_concat(command, output_path)
        print(f"saved_to={output_path}")
        print(f"segments={len(segment_paths)}")
        print(f"mode={'copy' if args.copy else 'reencode'}")
        success = True
    except BaseException:
        print(f"workdir_kept={workdir}", file=sys.stderr)
        raise
    finally:
        if cleanup_workdir and not args.keep_workdir and success:
            shutil.rmtree(workdir, ignore_errors=True)
    return 0


def submit_command(args: argparse.Namespace) -> int:
    body = build_submit_body(args)
    if args.dry_run:
        print_dry_run(SUBMIT_ACTION, body)
        return 0

    access_key_id, secret_access_key, session_token = load_credentials(args)
    response = request_json(
        access_key_id=access_key_id,
        secret_access_key=secret_access_key,
        session_token=session_token,
        action=SUBMIT_ACTION,
        body=body,
        base_url=args.base_url,
    )
    if args.pretty:
        print_json(response)
    else:
        summarize_submit(response)

    if response.get("code") != 10000:
        return 2
    if not args.wait:
        return 0

    task_id = None
    data = response.get("data")
    if isinstance(data, dict):
        task_id = data.get("task_id")
    if not task_id:
        raise SystemExit("Submit response did not include task_id.")

    get_args = argparse.Namespace(
        access_key_id=args.access_key_id,
        secret_access_key=args.secret_access_key,
        session_token=args.session_token,
        req_key=args.req_key,
        task_id=task_id,
        req_json=args.req_json,
        content_producer=args.content_producer,
        producer_id=args.producer_id,
        content_propagator=args.content_propagator,
        propagate_id=args.propagate_id,
        base_url=args.base_url,
        dry_run=False,
        pretty=args.pretty,
    )

    while True:
        time.sleep(args.poll_interval)
        response = get_command(get_args, return_response=True)
        if args.pretty:
            print_json(response)
        else:
            summarize_get(response)

        data = response.get("data") if isinstance(response.get("data"), dict) else {}
        status = data.get("status")
        if response.get("code") != 10000:
            return 2
        if status in IN_PROGRESS:
            continue
        if status in TERMINAL:
            return 0 if is_query_success(response) else 2
        print(f"Unexpected task status: {status!r}", file=sys.stderr)
        return 2


def get_command(
    args: argparse.Namespace,
    *,
    return_response: bool = False,
) -> dict[str, Any] | int:
    body = build_get_body(args)
    if args.dry_run:
        print_dry_run(GET_ACTION, body)
        return 0

    access_key_id, secret_access_key, session_token = load_credentials(args)
    response = request_json(
        access_key_id=access_key_id,
        secret_access_key=secret_access_key,
        session_token=session_token,
        action=GET_ACTION,
        body=body,
        base_url=args.base_url,
    )
    if return_response:
        return response
    if args.pretty:
        print_json(response)
    else:
        summarize_get(response)
    return query_exit_code(response)


def add_credential_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--access-key-id", help="Volcengine AccessKeyId.")
    parser.add_argument("--secret-access-key", help="Volcengine SecretAccessKey.")
    parser.add_argument("--session-token", help="STS session token.")
    parser.add_argument("--base-url", default=BASE_URL, help="Visual OpenAPI base URL.")
    parser.add_argument("--req-key", default=DEFAULT_REQ_KEY, help="Business req_key.")


def add_req_json_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--req-json", help="Raw req_json string.")
    parser.add_argument("--content-producer", help="AIGC meta content_producer.")
    parser.add_argument("--producer-id", help="AIGC meta producer_id.")
    parser.add_argument("--content-propagator", help="AIGC meta content_propagator.")
    parser.add_argument("--propagate-id", help="AIGC meta propagate_id.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Submit and query Jimeng Video 3.0 Pro tasks with Volcengine AK/SK signing."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    submit = subparsers.add_parser("submit", help="Submit a video generation task.")
    add_credential_args(submit)
    add_req_json_args(submit)
    submit.add_argument("--prompt", help="Text prompt.")
    submit.add_argument("--image-url", help="Single image URL for first-frame image-to-video.")
    submit.add_argument("--image-file", help="Local image file to be base64-encoded.")
    submit.add_argument("--seed", type=int, help="Random seed. Docs default to -1.")
    submit.add_argument(
        "--frames",
        type=int,
        choices=FRAME_CHOICES,
        help="Total frame count. Common durations: 121=5s, 241=10s.",
    )
    submit.add_argument(
        "--aspect-ratio",
        choices=["16:9", "4:3", "1:1", "3:4", "9:16", "21:9"],
        help="Aspect ratio. Only effective in text-to-video.",
    )
    submit.add_argument("--dry-run", action="store_true", help="Print query/body without sending.")
    submit.add_argument("--pretty", action="store_true", help="Pretty-print full JSON response.")
    submit.add_argument("--wait", action="store_true", help="Poll until the task reaches a terminal status.")
    submit.add_argument(
        "--poll-interval",
        type=int,
        default=15,
        help="Polling interval in seconds when --wait is enabled.",
    )
    submit.set_defaults(func=submit_command)

    get = subparsers.add_parser("get", help="Query an existing task.")
    add_credential_args(get)
    add_req_json_args(get)
    get.add_argument("task_id", help="Task id returned by submit.")
    get.add_argument("--dry-run", action="store_true", help="Print query/body without sending.")
    get.add_argument("--pretty", action="store_true", help="Pretty-print full JSON response.")
    get.set_defaults(func=get_command)

    make_15s = subparsers.add_parser(
        "make-15s",
        help="Generate a 15-second final video in one run by auto-splitting, downloading, and concatenating.",
    )
    add_credential_args(make_15s)
    add_req_json_args(make_15s)
    make_15s.add_argument("--prompt", required=True, help="Base prompt for the whole 15-second video.")
    make_15s.add_argument("--image-url", help="Optional first-frame image URL.")
    make_15s.add_argument("--image-file", help="Optional local first-frame image file.")
    make_15s.add_argument("--seed", type=int, help="Random seed. Reused across all segments.")
    make_15s.add_argument(
        "--aspect-ratio",
        choices=["16:9", "4:3", "1:1", "3:4", "9:16", "21:9"],
        help="Aspect ratio. Only effective in text-to-video.",
    )
    make_15s.add_argument(
        "--mode",
        choices=["auto", "5+10", "5+5+5"],
        default="auto",
        help="How to build 15 seconds. auto defaults to 5+10 for fewer API calls.",
    )
    make_15s.add_argument(
        "--reuse-image",
        action="store_true",
        help="Reuse the same image on every segment when image-to-video is used.",
    )
    make_15s.add_argument(
        "--dir",
        default=str(concat_helper.DEFAULT_OUTPUT_DIR),
        help="Output directory when --output is not provided.",
    )
    make_15s.add_argument("--output", help="Explicit output file path for the merged 15-second video.")
    make_15s.add_argument("--overwrite", action="store_true", help="Overwrite the target output file if it exists.")
    make_15s.add_argument(
        "--copy",
        action="store_true",
        help="Use stream copy instead of re-encoding during merge. Only works when segments are compatible.",
    )
    make_15s.add_argument("--workdir", help="Directory for intermediate segment files and concat list.")
    make_15s.add_argument(
        "--keep-workdir",
        action="store_true",
        help="Keep intermediate segment files and concat list after a successful merge.",
    )
    make_15s.add_argument(
        "--download-timeout",
        type=int,
        default=300,
        help="Download timeout in seconds for each generated segment.",
    )
    make_15s.add_argument("--dry-run", action="store_true", help="Print the auto-generated segment plan without sending.")
    make_15s.add_argument(
        "--poll-interval",
        type=int,
        default=15,
        help="Polling interval in seconds while waiting for each segment.",
    )
    make_15s.set_defaults(func=make_15s_command)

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
