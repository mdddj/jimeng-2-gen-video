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

10 秒示例：

```bash
python3 scripts/jimeng_video_task.py submit \
  --prompt "城市高楼天台，镜头缓慢环绕人物，风吹动衣角，电影感夜景" \
  --frames 241 \
  --aspect-ratio 16:9 \
  --wait
```

### 15 秒需求的处理方式

这个接口不能直接生成 15 秒，但这个仓库已经提供了一键命令。

如果用户要 `15 秒`，优先直接执行：

```bash
python3 scripts/jimeng_video_task.py make-15s \
  --prompt "女生站在城市高楼天台，夜风吹动衣角，镜头环绕推进，电影感夜景" \
  --aspect-ratio 16:9 \
  --output ./output-15s.mp4
```

这个命令会自动做完这些事：

- 自动拆成 `5+10` 或按参数改成 `5+5+5`
- 自动提交每一段视频生成任务
- 自动轮询等待结果
- 自动下载每一段视频
- 自动调用 `ffmpeg` 合并成最终的 `15 秒` 视频

如果用户要 `15 秒`，应该改成分段生成，再合并：

- 方案 A：生成 `1 个 5 秒` + `1 个 10 秒`
- 方案 B：生成 `3 个 5 秒`

分段提示词要保持这些信息一致，避免拼接后跳变太明显：

- 主体一致：人物、服装、发型、道具不要变
- 场景一致：时间、天气、光线、地点保持连续
- 风格一致：写清同一套镜头语言和质感
- 动作衔接：后一段要从前一段的结尾动作自然接上

推荐把 15 秒内容先拆成分镜，再逐段生成：

1. 第 1 段先建立主体、场景和镜头起势
2. 第 2 段延续同一动作或镜头运动
3. 第 3 段完成收束、停顿或视线落点

示例拆法：

```text
总目标：15 秒，女生站在城市天台，夜风吹动衣角，镜头环绕推进，电影感夜景

片段 1（5 秒）：
女生站在城市高楼天台边缘，夜风吹动衣角和发丝，镜头从中景缓慢向前推进，远处城市灯光虚化，电影感夜景，情绪克制安静

片段 2（5 秒）：
保持同一女生、同一服装、同一夜景天台场景，延续上一镜头，镜头开始缓慢环绕人物半圈，人物轻微转头看向远处，风继续吹动发丝，电影感夜景，运动自然连贯

片段 3（5 秒）：
保持同一女生、同一服装、同一夜景天台场景，延续上一镜头的环绕运动并逐渐靠近，人物缓慢抬眼看向镜头，最后停在近景，城市灯光在背景中散景化，电影感夜景，结尾稳定
```

默认一键命令会走 `5+10`，因为 API 调用次数更少。

如果用户明确要 `3 个 5 秒`，再改成：

```bash
python3 scripts/jimeng_video_task.py make-15s \
  --prompt "女生站在城市高楼天台，夜风吹动衣角，镜头环绕推进，电影感夜景" \
  --aspect-ratio 16:9 \
  --mode 5+5+5 \
  --output ./output-15s.mp4
```

如果用户已经手头有分段视频，再使用仓库里的合并脚本：

```bash
# 3 个 5 秒
python3 scripts/jimeng_video_concat.py \
  ./part1.mp4 ./part2.mp4 ./part3.mp4 \
  --output ./output-15s.mp4

# 1 个 5 秒 + 1 个 10 秒
python3 scripts/jimeng_video_concat.py \
  ./part1-5s.mp4 ./part2-10s.mp4 \
  --output ./output-15s.mp4
```

脚本默认会调用 `ffmpeg` 做 concat 后重新编码，兼容性更高。

如果你想直接手写 `ffmpeg`，可用下面这个命令：

```bash
cat > concat.txt <<'EOF'
file 'part1.mp4'
file 'part2.mp4'
file 'part3.mp4'
EOF

ffmpeg -y -hide_banner \
  -f concat -safe 0 -i concat.txt \
  -c:v libx264 -c:a aac \
  output-15s.mp4
```

如果是 `5 秒 + 10 秒`，就把 `concat.txt` 改成两行文件列表即可。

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

- `frames`：只支持 `121` 或 `241`
- `aspect_ratio`：只在文生视频里生效
- 图片：只支持 1 张，URL 或 Base64 二选一
- Base64 图片：仅支持 JPEG / PNG，最大 4.7 MB
- 图片分辨率：最大 `4096×4096`，最短边不低于 `320`，长短边比不超过 `3`

## 提示词结构

建议按顺序写：主体 → 动作 → 场景 → 镜头运动 → 风格。详见 `references/prompt_patterns.md`。

## 参考文档

- `references/visual_api_summary.md`：接口、鉴权、字段、状态码、错误码
- `references/prompt_patterns.md`：提示词写法
