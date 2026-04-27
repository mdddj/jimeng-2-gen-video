# Jimeng Video 3.0 Pro Skill

这个仓库提供一个面向火山引擎“即梦视频 3.0 Pro”的 skill。

它现在使用的是火山引擎视觉服务 OpenAPI，不再使用之前错误的 Ark / `ARK_API_KEY` 方案。

## 仓库内容

- `SKILL.md`: skill 主说明
- `references/visual_api_summary.md`: 即梦视频 3.0 Pro 接口和签名摘要
- `references/prompt_patterns.md`: 提示词写法
- `scripts/jimeng_video_task.py`: 本地调试和实际调用脚本
- `scripts/jimeng_video_download.py`: 把 `video_url` 下载到本地电脑

## 这次接口的正确凭证是什么

不是 `ARK_API_KEY`。

你需要的是：

- `AccessKeyId`
- `SecretAccessKey`

脚本默认优先读取这些环境变量：

```bash
export VOLC_ACCESS_KEY_ID="your_access_key_id"
export VOLC_SECRET_ACCESS_KEY="your_secret_access_key"
```

也可以临时通过命令行传参：

```bash
python3 scripts/jimeng_video_task.py submit \
  --access-key-id "your_access_key_id" \
  --secret-access-key "your_secret_access_key" \
  --prompt "夜晚的海边栈道，镜头缓慢推进"
```

## 支持的能力

基于当前官方文档，这个 skill 只覆盖：

- 文生视频
- 首帧图生视频
- 提交异步任务
- 轮询查询任务结果
- 下载生成完成后的 `video_url`
- `req_json` / `aigc_meta` 配置

它不再覆盖这些旧能力：

- Ark / Seedance 2.0
- `ARK_API_KEY`
- 多模态参考图 / 视频 / 音频
- 首尾帧
- Webhook
- 尾帧续写
- `generate_audio`

## 安装方式

如果你只是把它作为本地 skill 安装，直接克隆到你的 skills 目录即可：

```bash
git clone https://github.com/mdddj/jimeng-2-gen-video.git ~/.codex/skills/jimeng-2-gen-video
```

如果你的本地技能目录不是 `~/.codex/skills`，改成你自己的路径。

## 如何触发这个 skill

安装后，下面这些请求都应该触发它：

- “帮我调用即梦视频 3.0 Pro 生成一个视频”
- “给我一个 CVSync2AsyncSubmitTask 的请求体”
- “用 AccessKeyId 和 SecretAccessKey 签名调用即梦视频接口”
- “帮我轮询这个即梦任务的结果”
- “帮我把本地图片转成 base64 提交首帧图生视频”

## 快速使用

### 1. 查看提交 JSON，不真正发送

```bash
python3 scripts/jimeng_video_task.py submit \
  --prompt "夜晚的海边栈道，镜头缓慢推进，电影感光影" \
  --frames 121 \
  --aspect-ratio 16:9 \
  --dry-run
```

### 2. 文生视频

```bash
export VOLC_ACCESS_KEY_ID="your_access_key_id"
export VOLC_SECRET_ACCESS_KEY="your_secret_access_key"

python3 scripts/jimeng_video_task.py submit \
  --prompt "夜晚的海边栈道，镜头缓慢推进，电影感光影" \
  --frames 121 \
  --aspect-ratio 16:9 \
  --wait
```

如果你要尝试生成 `15 秒`，传 `--frames 361`：

```bash
python3 scripts/jimeng_video_task.py submit \
  --prompt "夜晚的海边栈道，镜头缓慢推进，电影感光影" \
  --frames 361 \
  --aspect-ratio 16:9 \
  --wait
```

说明：本地脚本已允许 `361`，是否对你的账号和当前接口开放，以服务端实际返回为准。

### 3. 首帧图生视频

```bash
python3 scripts/jimeng_video_task.py submit \
  --image-url "https://example.com/first-frame.png" \
  --prompt "人物缓慢抬头看向镜头，风吹动发丝" \
  --frames 121 \
  --wait
```

### 4. 使用本地图片文件

```bash
python3 scripts/jimeng_video_task.py submit \
  --image-file ./first-frame.png \
  --prompt "人物缓慢抬头看向镜头，风吹动发丝" \
  --frames 121 \
  --dry-run
```

### 5. 查询已有任务

```bash
python3 scripts/jimeng_video_task.py get <task_id> --pretty
```

### 6. 把 `video_url` 下载到本地

直接传 URL：

```bash
python3 scripts/jimeng_video_download.py "https://example.com/generated.mp4?token=123"
```

直接传 `video_url=...` 这一整行：

```bash
python3 scripts/jimeng_video_download.py "video_url=https://example.com/generated.mp4?token=123"
```

如果你把任务输出保存成了日志文件，也可以直接喂日志：

```bash
python3 scripts/jimeng_video_task.py submit \
  --prompt "夜晚的海边栈道，镜头缓慢推进，电影感光影" \
  --frames 121 \
  --aspect-ratio 16:9 \
  --wait | tee /tmp/jimeng-task.log

python3 scripts/jimeng_video_download.py /tmp/jimeng-task.log
```

默认会下载到：

```bash
~/Downloads/jimeng-2-gen-video/
```

如果你想自己指定路径：

```bash
python3 scripts/jimeng_video_download.py \
  "video_url=https://example.com/generated.mp4?token=123" \
  --output ~/Downloads/my-jimeng-video.mp4
```

## 常用参数

提交任务最常用的是：

- `--prompt`
- `--image-url`
- `--image-file`
- `--frames`
- `--aspect-ratio`
- `--seed`

查询任务最常用的是：

- `task_id`

下载视频最常用的是：

- `source`
- `--output`
- `--dir`
- `--overwrite`

## 约束和注意事项

- 请求地址固定是 `https://visual.volcengineapi.com`
- Query 固定用 `Action + Version`
- 签名固定 `Region=cn-north-1`、`Service=cv`
- `req_key` 固定是 `jimeng_ti2v_v30_pro`
- 图片场景只支持 1 张图片
- `frames` 可传 `121`、`241`、`361`
- 常见换算：`121=5 秒`、`241=10 秒`、`361=15 秒`
- `361` 是本地脚本放开的 15 秒尝试值，服务端是否接受以实际接口返回为准
- `aspect_ratio` 只在文生视频里生效
- `video_url` 只有 1 小时有效
- 任务可能在 12 小时后查不到
- 下载脚本默认把视频保存到 `~/Downloads/jimeng-2-gen-video/`

## 进一步阅读

- [SKILL.md](./SKILL.md)
- [references/visual_api_summary.md](./references/visual_api_summary.md)
- [references/prompt_patterns.md](./references/prompt_patterns.md)

官方文档：

- [即梦视频 3.0 Pro 文档](https://www.volcengine.com/docs/85621/1777001?lang=zh)
- [公共参数](https://www.volcengine.com/docs/6440/1185530)
- [API 签名调用指南](https://www.volcengine.com/docs/6369/67268)
