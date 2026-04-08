# Ark Seedance Video API Summary

基于火山引擎官方文档整理，访问时间为 2026-04-08。

- 教程页: https://www.volcengine.com/docs/82379/2298881?lang=zh
- API 参考页: https://www.volcengine.com/docs/82379/1520757?lang=zh

## 1. Core Endpoint

- Create task: `POST https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks`
- Get task: `GET https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks/{id}`

认证方式：

- 仅 API Key 鉴权。
- 请求头：`Authorization: Bearer $ARK_API_KEY`
- `Content-Type: application/json`

这是异步接口：

1. 先创建任务，拿到 `id`
2. 再轮询查询接口，直到任务进入终态
3. 成功后下载 `content.video_url`

常见终态：

- `succeeded`
- `failed`
- `expired`

## 2. Seedance 2.0 / 2.0 fast Rules

即梦 2.0 主路径重点看这些：

- 支持文生视频
- 支持首帧图生视频
- 支持首尾帧图生视频
- 支持多模态参考生视频
- 支持参考图片 `0~9`
- 支持参考视频 `0~3`
- 支持参考音频 `0~3`
- 音频不能单独输入，至少配 1 个参考图或参考视频
- 支持 `generate_audio`
- 支持 `return_last_frame`
- 支持 `ratio=adaptive`
- `duration` 支持 `[4, 15]` 或 `-1`
- `resolution` 只看 `480p` / `720p`
- 不支持 `service_tier=flex`
- 暂不支持 `frames`
- 暂不支持 `camera_fixed`

限制说明：

- 官方文档明确说明，Seedance 2.0 系列不支持直接上传含真人人脸的参考图/视频。
- API 参考页同时写明，自 2026-03-11 起，支持把本账号下 Seedance 2.0 / 2.0 fast 产出的视频再次作为输入素材做编辑或延长；这个例外只适用于账号内已生成的视频素材。

## 3. High-Value Request Fields

### Required

- `model`: 模型 ID 或 Endpoint ID
- `content`: 输入内容数组

### Frequently Used

- `callback_url`
- `return_last_frame`
- `generate_audio`
- `resolution`
- `ratio`
- `duration`
- `seed`
- `watermark`
- `tools`

### Sometimes Used

- `execution_expires_after`
- `draft`
- `service_tier`
- `safety_identifier`

## 4. Content Shapes

### Text only

```json
{
  "model": "YOUR_MODEL_ID",
  "content": [
    {
      "type": "text",
      "text": "清晨的海边栈道，镜头缓慢前推"
    }
  ],
  "resolution": "720p",
  "ratio": "16:9",
  "duration": 5
}
```

### First-frame image to video

```json
{
  "model": "YOUR_MODEL_ID",
  "content": [
    {
      "type": "text",
      "text": "女孩向镜头挥手，头发被风吹动"
    },
    {
      "type": "image_url",
      "role": "first_frame",
      "image_url": {
        "url": "https://example.com/first.png"
      }
    }
  ],
  "resolution": "720p",
  "ratio": "adaptive",
  "duration": 5
}
```

### First and last frame

```json
{
  "model": "YOUR_MODEL_ID",
  "content": [
    {
      "type": "text",
      "text": "人物从回头到微笑，镜头稳定跟拍"
    },
    {
      "type": "image_url",
      "role": "first_frame",
      "image_url": {
        "url": "https://example.com/first.png"
      }
    },
    {
      "type": "image_url",
      "role": "last_frame",
      "image_url": {
        "url": "https://example.com/last.png"
      }
    }
  ],
  "duration": 5,
  "return_last_frame": true
}
```

### Multimodal reference video generation

```json
{
  "model": "YOUR_MODEL_ID",
  "content": [
    {
      "type": "text",
      "text": "[图1]中的角色走入[视频1]中的街道场景，保持纪实摄影风格"
    },
    {
      "type": "image_url",
      "role": "reference_image",
      "image_url": {
        "url": "https://example.com/char.png"
      }
    },
    {
      "type": "video_url",
      "role": "reference_video",
      "video_url": {
        "url": "https://example.com/street.mp4"
      }
    },
    {
      "type": "audio_url",
      "role": "reference_audio",
      "audio_url": {
        "url": "https://example.com/ambient.wav"
      }
    }
  ],
  "resolution": "720p",
  "ratio": "adaptive",
  "duration": 6,
  "generate_audio": true
}
```

## 5. Parameter Notes

### `generate_audio`

- 仅 Seedance 2.0 / 2.0 fast、Seedance 1.5 pro 支持
- 官方默认值为 `true`
- 文档建议把对白放到引号里，便于模型生成更稳定的人声
- 输出的有声视频为单声道

### `return_last_frame`

- 默认 `false`
- 开启后可在查询接口结果里拿到尾帧
- 适合串联多个连续镜头

### `ratio`

可选值：

- `16:9`
- `4:3`
- `1:1`
- `3:4`
- `9:16`
- `21:9`
- `adaptive`

`adaptive` 规则：

- 文生视频：由模型根据提示词选
- 首帧 / 首尾帧：根据首帧图比例适配
- 多模态参考：根据任务意图和第一个媒体文件综合适配

### `duration`

- Seedance 2.0 / 2.0 fast: `[4, 15]` 或 `-1`
- `-1` 表示让模型自动决定整数秒时长

### `seed`

- 取值：`[-1, 2^32-1]`
- `-1` 表示随机
- 相同请求 + 相同 `seed` 只能保证结果相近，不能保证逐像素一致

### `tools`

即梦 2.0 / 2.0 fast 支持工具调用。当前文档提到：

- `web_search`

适合生成强时效性内容时启用，但会增加时延。

## 6. Media Input Limits

### Images

- URL / Base64 / `asset://<ASSET_ID>`
- 格式：`jpeg`, `png`, `webp`, `bmp`, `tiff`, `gif`
- 宽高比：`(0.4, 2.5)`
- 宽高长度：`[300, 6000]` px
- 单图小于 `30 MB`
- 整体请求体不超过 `64 MB`

数量：

- 首帧图生视频：1 张
- 首尾帧图生视频：2 张
- Seedance 2.0 / 2.0 fast 参考图：1~9 张

### Videos

- URL / `asset://<ASSET_ID>`
- 格式：`mp4`, `mov`
- 分辨率：`480p`, `720p`
- 单视频时长：`[2, 15]` 秒
- 最多 3 个参考视频
- 所有参考视频总时长不超过 `15` 秒
- 单视频不超过 `50 MB`
- FPS: `[24, 60]`

### Audio

- URL / Base64 / `asset://<ASSET_ID>`
- 格式：`wav`, `mp3`
- 单音频时长：`[2, 15]` 秒
- 最多 3 段参考音频
- 所有参考音频总时长不超过 `15` 秒
- 单音频不超过 `15 MB`

## 7. Operational Advice

- 先用 `--dry-run` 看 JSON，确认场景和 role 没混。
- 对即梦 2.0 / 2.0 fast，不要传 `frames`、`camera_fixed`、`service_tier=flex`。
- 优先在 request body 里传 `resolution`、`ratio`、`duration`、`seed`、`watermark`。
- 成功后立即下载视频。官方文档写明任务数据和结果不会永久保存。
- 如果用户要持续生成连续镜头，开启 `return_last_frame` 并把尾帧作为下一段的 `first_frame`。
