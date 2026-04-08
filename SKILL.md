---
name: jimeng-2-gen-video
description: 使用火山引擎视觉服务的即梦视频 3.0 Pro 提交和查询异步视频生成任务，并把返回的 video_url 下载到本地。适用于用户提到即梦视频 3.0 Pro、CVSync2AsyncSubmitTask、CVSync2AsyncGetResult、visual.volcengineapi.com、AccessKeyId、SecretAccessKey、AK/SK 签名、文生视频、首帧图生视频、下载 video_url、AIGC 隐式标识等场景。
---

# Jimeng Video 3.0 Pro

这个 skill 当前针对火山引擎视觉服务的“即梦视频 3.0 Pro”接口，不再使用 Ark/Seedance 2.0 的 `ARK_API_KEY` 模式。

## Quick Start

先确认 4 件事：

1. 你拿到的是 `AccessKeyId` 和 `SecretAccessKey`，不是 `ARK_API_KEY`。
2. 请求地址固定是 `https://visual.volcengineapi.com`。
3. 固定 Query 参数是 `Action=CVSync2AsyncSubmitTask` / `Action=CVSync2AsyncGetResult`，`Version=2022-08-31`。
4. 固定签名信息是 `Region=cn-north-1`、`Service=cv`。

这个接口是异步任务接口：

1. 先提交任务
2. 拿到 `task_id`
3. 再轮询查询结果
4. 查询返回 `done` 且外层 `code=10000` 时，再读取 `data.video_url`

常用脚本：

- `python3 scripts/jimeng_video_task.py submit ... --dry-run`
- `python3 scripts/jimeng_video_task.py submit ... --wait`
- `python3 scripts/jimeng_video_task.py get <task_id>`
- `python3 scripts/jimeng_video_download.py "video_url=https://..."`

## Workflow

### 1. 选择生成模式

当前文档只覆盖两种模式：

- 文生视频：传 `prompt`
- 首帧图生视频：传 1 张图片 + 可选 `prompt`

不要再按旧 skill 的思路去组织这些内容：

- 多模态参考图 / 视频 / 音频
- 首尾帧
- Webhook
- 尾帧续写
- `generate_audio`
- `return_last_frame`

这些都不在这份新文档里。

### 2. 组织请求体

固定字段：

- `req_key = jimeng_ti2v_v30_pro`

常用业务字段：

- `prompt`
- `image_urls`
- `binary_data_base64`
- `seed`
- `frames`
- `aspect_ratio`
- `req_json`

组织规则：

- 文生视频：`prompt` 必填
- 首帧图生视频：图片必填，`prompt` 可选
- `image_urls` 和 `binary_data_base64` 二选一
- 图片场景只支持 1 张图片

如果需要配置 AIGC 隐式标识，把 JSON 字符串放到 `req_json`，常见结构见 `references/visual_api_summary.md`。

### 3. 请求签名

这个接口必须用火山引擎 OpenAPI Header 签名。

至少包含这些 Header：

- `Content-Type: application/json`
- `Host`
- `X-Date`
- `X-Content-Sha256`
- `Authorization`

如果是 STS 临时凭证，再加：

- `X-Security-Token`

签名串格式：

```text
HMAC-SHA256 Credential={AccessKeyId}/{ShortDate}/{Region}/{Service}/request, SignedHeaders={SignedHeaders}, Signature={Signature}
```

如果你不想手写签名，直接用 `scripts/jimeng_video_task.py`。

### 4. 轮询查询

查询请求体核心字段：

- `req_key`
- `task_id`
- `req_json`（可选）

状态重点看 `data.status`：

- `in_queue`
- `generating`
- `done`
- `not_found`
- `expired`

判断顺序：

1. 先看外层 `code`
2. 再看 `data.status`

成功条件：

- `code == 10000`
- `data.status == done`
- `data.video_url` 存在

失败时，优先回看外层 `code` 和 `message`。

### 5. 保存产物

两点不要忘：

- 查询成功后拿到的 `video_url` 只有 1 小时有效期
- 任务在 12 小时后可能查询不到

所以不要只保存 `task_id`，成功后要尽快下载结果。

如果用户已经拿到了 `video_url`，或者给你贴了完整任务输出，直接用 `scripts/jimeng_video_download.py` 下载，不要让用户手动再找一次链接。

## Script Usage

### 文生视频

```bash
export VOLC_ACCESS_KEY_ID="your_access_key_id"
export VOLC_SECRET_ACCESS_KEY="your_secret_access_key"

python3 scripts/jimeng_video_task.py submit \
  --prompt "一名女生站在海边栈道上，镜头缓慢推进，电影感光影" \
  --frames 121 \
  --aspect-ratio 16:9 \
  --wait
```

### 首帧图生视频

```bash
python3 scripts/jimeng_video_task.py submit \
  --image-url https://example.com/first-frame.png \
  --prompt "人物缓慢抬头看向镜头，头发被风吹动" \
  --frames 121 \
  --wait
```

### 本地图片转 Base64 提交

```bash
python3 scripts/jimeng_video_task.py submit \
  --image-file ./first-frame.png \
  --prompt "人物缓慢抬头看向镜头，头发被风吹动" \
  --frames 121 \
  --dry-run
```

先用 `--dry-run` 看 JSON，再真的发请求。

### 下载生成好的视频

```bash
python3 scripts/jimeng_video_download.py "video_url=https://example.com/generated.mp4?token=123"
```

也支持直接给任务日志文件：

```bash
python3 scripts/jimeng_video_download.py /tmp/jimeng-task.log
```

## Prompting Notes

即梦视频 3.0 Pro 的提示词仍然建议先写：

1. 主体
2. 主体动作
3. 场景
4. 镜头运动
5. 风格

详细写法看 `references/prompt_patterns.md`。

## Safety And Limits

主动检查这些限制：

- 图片场景只支持 1 张图
- 图片输入仅支持 URL 或 Base64
- Base64 图片仅支持 JPEG / PNG
- 图片最大 4.7 MB
- 图片分辨率最大 `4096 x 4096`
- 最短边不低于 `320`
- 长边 / 短边比例不超过 `3`
- `frames` 只支持 `121` 或 `241`
- `aspect_ratio` 只在文生视频里生效

## References

- `references/visual_api_summary.md`: 接口、鉴权、字段、状态、错误码和 JSON 结构
- `references/prompt_patterns.md`: 文生视频和首帧图生视频提示词写法
