---
name: jimeng-2-gen-video
description: 使用火山方舟 Ark 的即梦/Seedance 2.0、Seedance 2.0 fast 视频生成能力创建和查询视频任务。适用于用户提到即梦 2.0、Seedance、视频生成 API、文生视频、图生视频、首帧/首尾帧、参考图/参考视频/参考音频、多模态参考、生成有声视频、Webhook 回调、尾帧续写、火山方舟视频任务轮询等场景。
---

# Jimeng 2 Gen Video

使用这个 skill 时，默认以官方 Ark API 为准，优先走 request body 显式参数，不要再把 `--resolution`、`--ratio` 之类的控制参数拼到提示词末尾，除非用户明确要求兼容旧写法。

## Quick Start

先确认 4 件事：

1. 确认用户已经开通对应模型，并能提供可用的 `ARK_API_KEY`。
2. 确认实际要调用的模型 ID 或 Endpoint ID，不要想当然硬编码版本后缀。
3. 确认生成模式：文生视频、首帧图生视频、首尾帧图生视频、还是 Seedance 2.0 的多模态参考生视频。
4. 确认是否需要同步等待结果；视频生成是异步任务，常规流程都是 `POST` 创建任务，再 `GET` 轮询状态。

常用脚本：

- `python3 scripts/ark_video_task.py create ... --dry-run`
- `python3 scripts/ark_video_task.py create ... --wait`
- `python3 scripts/ark_video_task.py get <task_id>`

脚本覆盖常见路径。遇到脚本未覆盖的新字段时，直接按 `references/ark_api_summary.md` 里的 JSON 结构手工构造请求。

## Workflow

### 1. 选择生成模式

按下面的互斥规则选：

- 只有文本：文生视频。
- `first_frame` 1 张图：首帧图生视频。
- `first_frame` + `last_frame` 2 张图：首尾帧图生视频。
- `reference_image` / `reference_video` / `reference_audio`：多模态参考生视频，仅 Seedance 2.0 / 2.0 fast 支持。
- `draft_task`：基于样片生成正式视频，仅 Seedance 1.5 pro 支持，不属于即梦 2.0 主路径。

不要混用首尾帧模式和多模态参考模式。官方文档把它们视为不同场景。

### 2. 选择模型和关键参数

默认优先考虑以下参数：

- `resolution`
- `ratio`
- `duration`
- `seed`
- `generate_audio`
- `return_last_frame`
- `watermark`

如果用户没有特别要求，优先使用这些默认决策：

- 时长优先用 `duration`，不是 `frames`。
- 比例优先考虑 `adaptive`、`16:9`、`9:16`。
- 即梦 2.0/2.0 fast 需要声音时显式传 `generate_audio=true`。
- 需要拼接连续镜头时传 `return_last_frame=true`。

模型约束不要忘：

- Seedance 2.0 / 2.0 fast 不支持 `service_tier=flex`。
- Seedance 2.0 / 2.0 fast 暂不支持 `frames`。
- Seedance 2.0 / 2.0 fast 暂不支持 `camera_fixed`。
- Seedance 2.0 / 2.0 fast 的 `duration` 支持 `[4, 15]` 或 `-1`。
- Seedance 2.0 / 2.0 fast 的 `resolution` 只看 `480p` / `720p`。

更完整的限制、输入组合和媒体规格，打开 `references/ark_api_summary.md`。

### 3. 组织 content 数组

常见内容类型：

- `text`
- `image_url`
- `video_url`
- `audio_url`
- `draft_task`

常见 role：

- `first_frame`
- `last_frame`
- `reference_image`
- `reference_video`
- `reference_audio`

经验规则：

- 只有文生视频时，`content` 里只放一个 `text`。
- 首帧/首尾帧模式时，图片对象放在 `text` 后面即可。
- 多参考图时，提示词里可以用 `[图1]`、`[图2]` 指代不同图片。
- 参考音频不能单独输入，至少要配 1 个参考图或参考视频。

### 4. 创建任务并轮询

创建接口：

- `POST https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks`

查询接口：

- `GET https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks/{id}`

状态重点看：

- `queued`
- `running`
- `succeeded`
- `failed`
- `expired`

一旦成功：

- 从 `content.video_url` 下载视频。
- 如果请求里开了 `return_last_frame=true`，再读取尾帧字段用于续写。
- 尽快保存产物。官方文档说明任务数据和结果链接不会永久保留。

如果用户已经有公网服务，也可以让 Ark 通过 `callback_url` 推送任务状态。

## Script Usage

### 文生视频

```bash
python3 scripts/ark_video_task.py create \
  --model doubao-seedance-2-0 \
  --prompt "清晨的海边栈道，镜头缓慢前推，海风吹动路旁旗帜" \
  --resolution 720p \
  --ratio 16:9 \
  --duration 5 \
  --generate-audio true \
  --wait
```

### 首尾帧图生视频

```bash
python3 scripts/ark_video_task.py create \
  --model doubao-seedance-2-0 \
  --prompt "女孩从回头到微笑，镜头平稳跟拍" \
  --first-frame https://example.com/first.png \
  --last-frame https://example.com/last.png \
  --resolution 720p \
  --ratio adaptive \
  --duration 5 \
  --return-last-frame true \
  --wait
```

### 多模态参考生视频

```bash
python3 scripts/ark_video_task.py create \
  --model doubao-seedance-2-0 \
  --prompt "[图1]中的人物走入[视频1]的街道场景，整体保持纪实摄影风格" \
  --reference-image https://example.com/char.png \
  --reference-video https://example.com/street.mp4 \
  --reference-audio https://example.com/ambient.wav \
  --resolution 720p \
  --ratio adaptive \
  --duration 6 \
  --generate-audio true \
  --wait
```

先用 `--dry-run` 检查 JSON，再真的发请求。

## Prompting Notes

提示词默认按这个顺序写：

1. 主体
2. 主体动作
3. 背景或场景
4. 镜头运动
5. 风格
6. 声音或对白

直接打开 `references/prompt_patterns.md` 获取更细的写法和示例。

对有声视频：

- 把对白放进引号。
- 不要只写抽象情绪，尽量写清楚人声、环境音和镜头节奏。

## Safety And Limits

处理即梦 2.0 请求时，主动检查这些风险：

- Seedance 2.0 系列不支持直接上传含真人人脸的参考图/参考视频。
- 用户给的是大文件 Base64 时，提醒请求体上限。
- 结果下载链接不是永久保存，不能只返回 task id 就结束。
- 不要假设所有模型都支持所有参数；不确定时回看 `references/ark_api_summary.md`。

## References

- `references/ark_api_summary.md`: 接口、字段、模型能力、限制、常见 JSON 结构。
- `references/prompt_patterns.md`: 提示词组织方式、参考图引用写法、有声视频提示词技巧。
