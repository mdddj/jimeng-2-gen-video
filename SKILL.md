---
name: jimeng-2-gen-video
description: 使用火山引擎视觉服务的即梦视频 3.0 Pro 提交和查询异步视频生成任务，并把返回的 video_url 下载到本地。适用于用户提到即梦视频 3.0 Pro、CVSync2AsyncSubmitTask、CVSync2AsyncGetResult、visual.volcengineapi.com、VOLC_ACCESS_KEY_ID、VOLC_SECRET_ACCESS_KEY、AK/SK 签名、文生视频、首帧图生视频、下载 video_url 等场景。
---

# 即梦视频 3.0 Pro

## 环境配置

只需要配置两个环境变量：

```bash
export VOLC_ACCESS_KEY_ID="your_access_key_id"
export VOLC_SECRET_ACCESS_KEY="your_secret_access_key"
```

## 接口基本信息

- 请求地址：`https://visual.volcengineapi.com`
- 提交任务：`Action=CVSync2AsyncSubmitTask&Version=2022-08-31`
- 查询结果：`Action=CVSync2AsyncGetResult&Version=2022-08-31`
- 签名参数：`Region=cn-north-1`、`Service=cv`
- 固定字段：`req_key=jimeng_ti2v_v30_pro`

## 工作流程

这是一个异步任务接口：

1. 提交任务，拿到 `task_id`
2. 轮询查询，直到 `code=10000` 且 `data.status=done`
3. 读取 `data.video_url`，立即下载（链接 1 小时内有效）

## 生成模式

### 文生视频

`prompt` 必填，其余可选：

```bash
python3 scripts/jimeng_video_task.py submit \
  --prompt "一名女生站在海边栈道上，镜头缓慢推进，电影感光影" \
  --frames 121 \
  --aspect-ratio 16:9 \
  --wait
```

如果你要尝试 `15 秒`，传 `--frames 361`：

```bash
python3 scripts/jimeng_video_task.py submit \
  --prompt "一名女生站在海边栈道上，镜头缓慢推进，电影感光影" \
  --frames 361 \
  --aspect-ratio 16:9 \
  --wait
```

说明：本地脚本已允许 `361`，是否对你的账号和当前接口开放，以服务端实际返回为准。

### 首帧图生视频

图片必填（URL 或本地文件），`prompt` 可选：

```bash
# 图片 URL
python3 scripts/jimeng_video_task.py submit \
  --image-url https://example.com/first-frame.png \
  --prompt "人物缓慢抬头看向镜头，头发被风吹动" \
  --frames 121 \
  --wait

# 本地图片（先用 --dry-run 确认 JSON 再发请求）
python3 scripts/jimeng_video_task.py submit \
  --image-file ./first-frame.png \
  --frames 121 \
  --dry-run
```

### 查询任务

```bash
python3 scripts/jimeng_video_task.py get <task_id>
```

### 下载视频

视频默认保存到 `~/.openclaw/media/outbound/`，文件名格式为 `jimeng-video-{timestamp}.mp4`。

```bash
# 直接给 video_url
python3 scripts/jimeng_video_download.py "video_url=https://example.com/generated.mp4?token=123"

# 或者给任务日志文件
python3 scripts/jimeng_video_download.py /tmp/jimeng-task.log

# 指定输出目录或文件
python3 scripts/jimeng_video_download.py "video_url=..." --dir ~/Videos
python3 scripts/jimeng_video_download.py "video_url=..." --output ~/Videos/my-video.mp4
```

## 参数限制

- `frames`：可传 `121`、`241`、`361`
- 常见换算：`121=5 秒`、`241=10 秒`、`361=15 秒`
- `361` 是本地脚本放开的 15 秒尝试值，服务端是否接受以实际接口返回为准
- `aspect_ratio`：只在文生视频里生效
- 图片：只支持 1 张，URL 或 Base64 二选一
- Base64 图片：仅支持 JPEG / PNG，最大 4.7 MB
- 图片分辨率：最大 `4096×4096`，最短边不低于 `320`，长短边比不超过 `3`

## 提示词结构

建议按顺序写：主体 → 动作 → 场景 → 镜头运动 → 风格。详见 `references/prompt_patterns.md`。

## 参考文档

- `references/visual_api_summary.md`：接口、鉴权、字段、状态码、错误码
- `references/prompt_patterns.md`：提示词写法
