# Jimeng Video 3.0 Pro Visual API Summary

基于火山引擎官方文档整理，访问时间为 2026-04-08。

- 产品文档: https://www.volcengine.com/docs/85621/1777001?lang=zh
- 公共参数: https://www.volcengine.com/docs/6440/1185530
- API 签名调用指南: https://www.volcengine.com/docs/6369/67268
- Access Key 管理: https://www.volcengine.com/docs/6257/64983?lang=zh

## 1. Endpoint And Query

统一接口地址：

- `https://visual.volcengineapi.com`

提交任务：

- Query: `Action=CVSync2AsyncSubmitTask`
- Query: `Version=2022-08-31`

查询任务：

- Query: `Action=CVSync2AsyncGetResult`
- Query: `Version=2022-08-31`

固定业务服务信息：

- `Region=cn-north-1`
- `Service=cv`

固定 `req_key`：

- `jimeng_ti2v_v30_pro`

## 2. Credential Model

这不是 Ark API。

需要的是：

- `AccessKeyId`
- `SecretAccessKey`

如果使用 STS 临时凭证，再额外使用：

- `SessionToken`

脚本默认支持这些环境变量：

- `VOLC_ACCESS_KEY_ID`
- `VOLC_SECRET_ACCESS_KEY`
- `VOLC_SESSION_TOKEN`

也兼容：

- `ACCESS_KEY_ID`
- `SECRET_ACCESS_KEY`
- `SESSION_TOKEN`

## 3. Required Signature Headers

根据火山引擎 OpenAPI 公共参数文档，Header 签名至少需要：

- `Content-Type: application/json`
- `Host: visual.volcengineapi.com`
- `X-Date: YYYYMMDDTHHMMSSZ`
- `X-Content-Sha256: <payload sha256 hex>`
- `Authorization: HMAC-SHA256 Credential=...`

使用 STS 时额外加：

- `X-Security-Token`

Authorization 格式：

```text
HMAC-SHA256 Credential={AccessKeyId}/{ShortDate}/{Region}/{Service}/request, SignedHeaders={SignedHeaders}, Signature={Signature}
```

签名派生逻辑：

```text
kDate = HMAC(SecretAccessKey, ShortDate)
kRegion = HMAC(kDate, Region)
kService = HMAC(kRegion, Service)
kSigning = HMAC(kService, "request")
Signature = HexEncode(HMAC(kSigning, StringToSign))
```

## 4. Submit Request Body

最常用字段：

- `req_key` string, required
- `prompt` string, required in 文生视频
- `image_urls` array<string>, 图生视频时可选其一
- `binary_data_base64` array<string>, 图生视频时可选其一
- `seed` int, optional, default `-1`
- `frames` int, optional, default `121`
- `aspect_ratio` string, optional, default `16:9`
- `req_json` string, optional

请求示例：

```json
{
  "req_key": "jimeng_ti2v_v30_pro",
  "prompt": "千军万马",
  "seed": -1,
  "frames": 121,
  "aspect_ratio": "16:9"
}
```

首帧图生视频示例：

```json
{
  "req_key": "jimeng_ti2v_v30_pro",
  "image_urls": [
    "https://example.com/first-frame.png"
  ],
  "prompt": "人物缓慢抬头看向镜头",
  "seed": -1,
  "frames": 121
}
```

## 5. Query Request Body

最常用字段：

- `req_key` string, required
- `task_id` string, required
- `req_json` string, optional

示例：

```json
{
  "req_key": "jimeng_ti2v_v30_pro",
  "task_id": "7491596536074305586"
}
```

## 6. Response Highlights

### Submit Success

重点字段：

- `code`
- `message`
- `request_id`
- `data.task_id`

成功示例：

```json
{
  "code": 10000,
  "data": {
    "task_id": "7392616336519610409"
  },
  "message": "Success"
}
```

### Query Success

重点字段：

- `code`
- `message`
- `data.status`
- `data.video_url`
- `data.aigc_meta_tagged`

成功示例：

```json
{
  "code": 10000,
  "data": {
    "aigc_meta_tagged": true,
    "status": "done",
    "video_url": "https://xxxx"
  },
  "message": "Success"
}
```

## 7. Task Status

文档定义的状态：

- `in_queue`: 已提交
- `generating`: 已消费，处理中
- `done`: 处理完成，成功或失败都可能，需要结合外层 `code`
- `not_found`: 任务不存在或已过期
- `expired`: 任务过期，请重新提交

判断建议：

1. 先看 `code == 10000`
2. 再看 `data.status`
3. 最后再读 `data.video_url`

## 8. Input Constraints

### Prompt

- 中英文都支持
- 建议 400 字以内
- 最长不超过 800 字

### Images

- 图生视频仅支持输入 1 张图
- `image_urls` 和 `binary_data_base64` 二选一
- Base64 只支持 JPEG / PNG
- 文件大小最大 `4.7MB`
- 分辨率最大 `4096 x 4096`
- 最短边不低于 `320`
- 长边与短边比例不超过 `3`

### Frames

- 公式说明：`frames = 24 * n + 1`
- 当前可选值：`121`、`241`
- 对应常见时长：5 秒、10 秒

### Aspect Ratio

可选值：

- `16:9`
- `4:3`
- `1:1`
- `3:4`
- `9:16`
- `21:9`

默认值：

- `16:9`

注意：

- 只在文生视频场景下生效
- 图生视频会根据输入图片比例自动选最接近的比例

## 9. AIGC Meta / ReqJson

`req_json` 目前文档给出的常见用途是 AIGC 隐式标识。

示例：

```json
{
  "aigc_meta": {
    "content_producer": "001191440300192203821610000",
    "producer_id": "producer_id_test123",
    "content_propagator": "001191440300192203821610000",
    "propagate_id": "propagate_id_test123"
  }
}
```

调用时需要先序列化成字符串，再塞给 `req_json`。

## 10. Expiration Windows

- 生成结果 `video_url` 有效期：1 小时
- 任务查询窗口：12 小时左右，之后可能 `not_found`

## 11. Error Codes Worth Checking

常见错误码：

- `10000`: 成功
- `50411`: `Pre Img Risk Not Pass`
- `50412`: `Text Risk Not Pass`
- `50413`: `Post Text Risk Not Pass`
- `50429`: QPS 超限
- `50430`: 并发超限
- `50500`: Internal Error
- `50501`: Internal RPC Error
- `50518`: `Pre Img Risk Not Pass: Copyright`
- `50519`: `Post Img Risk Not Pass: Copyright`

调试时保留：

- `request_id`
- `code`
- `message`
