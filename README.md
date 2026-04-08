# Jimeng 2 Gen Video

一个面向火山方舟 Ark 的即梦 / Seedance 2.0 视频生成 skill。

这个仓库包含：

- `SKILL.md`: skill 主说明，供 agent 触发后加载
- `references/ark_api_summary.md`: Ark 视频生成 API 摘要
- `references/prompt_patterns.md`: 提示词写法和示例
- `scripts/ark_video_task.py`: 本地调试和直接调用 Ark API 的辅助脚本

## 适用场景

这个 skill 主要用于这些请求：

- 即梦 2.0 / Seedance 2.0 文生视频
- 首帧图生视频
- 首尾帧图生视频
- 多模态参考生视频
- 参考图 / 参考视频 / 参考音频混合生成
- 有声视频生成
- 视频任务轮询查询
- Webhook 回调
- 尾帧续写

## 前置条件

使用前请先准备：

1. 火山方舟账号
2. 已开通的 Seedance / 即梦视频模型
3. 可用的 `ARK_API_KEY`
4. 清楚你要调用的模型 ID 或 Endpoint ID

如果只是把这个 skill 安装进本地 skills 目录，`ARK_API_KEY` 不需要在安装时提供，但在真正发起视频生成请求时必须存在。

脚本读取 API Key 的优先级是：

1. 环境变量 `ARK_API_KEY`
2. 命令行参数 `--api-key`

也就是说，通常直接把 `ARK_API_KEY` 配在 shell 环境里就够了。

## 安装方式

### 方式一：直接作为本地 skill 安装

把仓库克隆到你的本地技能目录即可。示例：

```bash
git clone https://github.com/mdddj/jimeng-2-gen-video.git ~/.codex/skills/jimeng-2-gen-video
```

如果你的环境不是 `~/.codex/skills`，改成你自己的 skills 目录。

### 方式二：先克隆，再复制到已有 skills 目录

```bash
git clone https://github.com/mdddj/jimeng-2-gen-video.git
cp -R jimeng-2-gen-video ~/.codex/skills/
```

## 怎么触发这个 skill

安装后，直接用自然语言提需求即可。下面这些说法都应该触发它：

- “帮我用即梦 2.0 生成一个海边日出的 5 秒视频”
- “用 Seedance 2.0 做一个首帧图生视频”
- “我有首尾帧，两张图帮我生成过渡视频”
- “帮我写一个火山方舟视频生成 API 请求”
- “给我一个即梦 2.0 多模态参考生视频的 JSON”
- “轮询一下这个 Ark 视频任务状态”

## 推荐使用方式

### 1. 让 agent 直接组织请求

如果你是在 agent 环境里用这个 skill，最常见的做法是直接说目标：

```text
用即梦 2.0 生成一个 5 秒 16:9 的有声视频，内容是清晨海边栈道，镜头缓慢前推。
```

skill 会优先：

- 选择合适的生成模式
- 按官方 Ark API 组织 `content`
- 用 request body 显式传 `resolution`、`ratio`、`duration` 等参数
- 提醒模型约束，比如 Seedance 2.0 不支持 `frames`

### 2. 先用脚本本地 dry-run

如果你想先检查发出的 JSON，再真正发请求，先跑：

```bash
python3 scripts/ark_video_task.py create \
  --model doubao-seedance-2-0 \
  --prompt "清晨海边，镜头缓慢前推" \
  --resolution 720p \
  --ratio 16:9 \
  --duration 5 \
  --generate-audio true \
  --dry-run
```

### 3. 真正创建任务并等待完成

```bash
export ARK_API_KEY="your_api_key"

python3 scripts/ark_video_task.py create \
  --model doubao-seedance-2-0 \
  --prompt "清晨海边，镜头缓慢前推" \
  --resolution 720p \
  --ratio 16:9 \
  --duration 5 \
  --generate-audio true \
  --wait
```

### 4. 查询已有任务

```bash
python3 scripts/ark_video_task.py get <task_id> --pretty
```

如果你不想写入环境变量，也可以临时显式传参：

```bash
python3 scripts/ark_video_task.py get <task_id> --api-key "your_api_key" --pretty
```

## 常见示例

### 文生视频

```bash
python3 scripts/ark_video_task.py create \
  --model doubao-seedance-2-0 \
  --prompt "黄昏海边，镜头缓慢拉近，一个男生回头看向镜头" \
  --resolution 720p \
  --ratio 16:9 \
  --duration 5 \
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
  --prompt "[图1]中的人物走入[视频1]中的街道场景，整体保持纪实摄影风格" \
  --reference-image https://example.com/char.png \
  --reference-video https://example.com/street.mp4 \
  --reference-audio https://example.com/ambient.wav \
  --resolution 720p \
  --ratio adaptive \
  --duration 6 \
  --generate-audio true \
  --wait
```

## 注意事项

- 视频生成是异步任务，不是同步返回 MP4。
- 创建成功后要继续查询任务状态，直到 `succeeded`。
- 结果链接不是永久保存，成功后应尽快下载。
- Seedance 2.0 / 2.0 fast 不支持 `service_tier=flex`、`frames`、`camera_fixed`。
- Seedance 2.0 系列不支持直接上传含真人人脸的参考图 / 参考视频。
- 参考音频不能单独输入，至少要带一个参考图或参考视频。

## 进一步阅读

- [SKILL.md](./SKILL.md)
- [references/ark_api_summary.md](./references/ark_api_summary.md)
- [references/prompt_patterns.md](./references/prompt_patterns.md)

官方文档：

- [Seedance SDK 示例官方教程](https://www.volcengine.com/docs/82379/2298881?lang=zh)
- [Seedance 2.0 API 参考](https://www.volcengine.com/docs/82379/1520757?lang=zh)
