# Code Test Stub 详细说明

Code Test Stub 是一个轻量级 Python HTTP 测试桩项目，用于接口联调、回归测试、第三方接口模拟和复杂调用链验证。

它把“模拟调用方”和“模拟被调用方”放在同一个本地 Web 应用中：

- 模拟调用方：类似一个简化版 Postman，可配置 GET/POST、URL、请求头、请求体、签名方式，并保存为请求档案。
- 模拟被调用方：可配置 mock 路由，根据请求方法和路径返回自定义响应。
- Mock 流水线：mock 收到请求后，可按串行或并行方式继续调用其他接口，再把调用结果用于最终响应。
- 签名扩展：内置多种通用签名方法，也支持用户在后端快速添加自定义签名算法。

项目仅依赖 Python 标准库，不需要安装第三方包。

## 适用场景

- 本地模拟第三方接口，避免依赖真实外部环境。
- 在后端接口未完成时，提前为前端或调用方提供 mock 响应。
- 调试带签名的 HTTP 请求。
- 模拟“接口 A 收到请求后调用接口 B、C，再返回聚合结果”的链路。
- 构造复杂测试数据，验证异常状态码、错误响应、超时前置条件等场景。

## 项目结构

```text
code-test-stub/
├─ app.py                # 统一启动入口、静态文件服务和 HTTP 路由分发
├─ caller.py             # 模拟调用方：请求档案、发起 HTTP 请求、签名预生成
├─ mock_server.py        # 模拟被调用方：mock 规则、mock 响应、流水线调用
├─ signature_methods.py  # 可插拔签名方法和通用签名辅助函数
├─ stub_core.py          # 公共存储、常量、JSON 解析和响应工具
├─ static/               # Web UI 前端资源
├─ data/                 # 本地运行数据，首次启动后自动创建
├─ README.md             # 英文简要说明
└─ README.zh-CN.md       # 中文详细说明
```

## 快速启动

进入项目目录：

```powershell
cd code-test-stub
```

启动服务：

```powershell
python app.py
```

打开 Web 页面：

```text
http://127.0.0.1:8765
```

Mock 接口统一挂载在：

```text
http://127.0.0.1:8765/mock/<your-path>
```

例如 mock 路径配置为 `/users`，则访问地址为：

```text
http://127.0.0.1:8765/mock/users
```

如需修改端口，可设置环境变量：

```powershell
$env:CODE_TEST_STUB_PORT="9000"
python app.py
```

## Web 页面功能概览

页面顶部有两个主要页签：

- `Caller`：模拟调用方，用来配置并发送 HTTP 请求。
- `Mock Server`：模拟被调用方，用来维护 mock 规则和下游调用流水线。

所有配置会保存到本地 JSON 文件中，重启后仍可继续使用。

## 模拟调用方

模拟调用方用于主动发起 HTTP 请求。它支持：

- GET / POST
- 自定义 URL
- 自定义 Headers JSON
- 自定义 Request Body
- 保存请求档案
- 切换请求档案
- 删除请求档案
- JSON 格式化
- 请求签名
- 预生成签名并回填到请求头或请求体

### 示例：调用本地 mock 接口

先在 `Mock Server` 中创建一条规则：

```text
Method: GET
Path: /hello
Status: 200
Response Headers:
{
  "Content-Type": "application/json"
}
Response Body:
{
  "message": "hello",
  "query": {{mock.query}}
}
```

然后在 `Caller` 中配置：

```text
Method: GET
URL: http://127.0.0.1:8765/mock/hello?name=Codex
Headers:
{
  "Accept": "application/json"
}
Body:

```

点击 `Send` 后，会看到 mock 接口返回的数据。

## 请求签名

调用方支持启用签名。签名配置包含：

- `Method`：签名算法。
- `Target`：签名写入位置，可选 Header 或 Body JSON Field。
- `Secret`：密钥。
- `Header`：写入请求头时使用的 header 名，默认 `X-Signature`。
- `Body Field`：写入请求体时使用的 JSON 字段名，默认 `signature`。
- `Content Template`：签名原文模板。
- `Params JSON`：额外签名参数。
- `Body Field Assembly`：从请求体中按指定字段和顺序组装签名原文。
- `Body Timestamp`：发送前把当前时间写入请求体指定字段，再参与签名。

### 内置签名方法

内置方法定义在 [signature_methods.py](C:/MyProgram/Code/MyCode/Codex/code-test-stub/signature_methods.py)：

```text
hmac_sha256_hex
hmac_sha256_base64
hmac_md5_hex
sha256_hex
md5_hex
bearer_token
```

### 默认签名原文

默认签名模板为：

```text
{{method}}
{{path}}
{{body}}
```

等价于：

```text
METHOD + "\n" + PATH_WITH_QUERY + "\n" + BODY
```

### 签名模板变量

签名模板中可使用：

```text
{{method}}       # GET 或 POST
{{url}}          # 完整 URL
{{path}}         # path + query
{{path_only}}    # 仅 path
{{query}}        # query JSON
{{body}}         # 原始请求体
{{body_json}}    # 规范化 JSON 请求体
{{headers_json}} # 规范化 JSON 请求头
{{secret}}       # 密钥
{{timestamp}}    # 当前秒级时间戳
{{param:name}}   # Params JSON 中的 name 字段
```

### 按请求体字段组装签名原文

如果接口要求“从请求体中取指定字段，按固定顺序拼接后签名”，可以启用 `Body Field Assembly`。

配置项：

```text
Use selected body fields as signature content: checked
Fields: userId,amount,timestamp
Separator: &
Item Template: {{key}}={{value}}
Skip missing fields: unchecked
```

请求体：

```json
{
  "userId": "10001",
  "amount": 99,
  "timestamp": "20260618010924"
}
```

最终参与签名的原文为：

```text
userId=10001&amount=99&timestamp=20260618010924
```

如果希望只拼接字段值，可以把 `Item Template` 改为：

```text
{{value}}
```

并把 `Separator` 设置为：

```text
|
```

则签名原文为：

```text
10001|99|20260618010924
```

字段支持点路径和数组下标：

```text
user.id,items.0.sku,amount
```

对应请求体：

```json
{
  "user": {
    "id": "u1"
  },
  "items": [
    {
      "sku": "A001"
    }
  ],
  "amount": 99
}
```

可组装为：

```text
user.id=u1&items.0.sku=A001&amount=99
```

启用 `Body Field Assembly` 后，会优先使用字段组装结果作为签名原文，不再使用 `Content Template`。

### 请求体自动写入时间戳

如果接口要求请求体中带时间戳，可以启用 `Body Timestamp`。

配置项：

```text
Put current timestamp into request body before signing: checked
Field: timestamp
Format: YYYYMMDDHHMMSS
```

发送前，请求体会自动追加或覆盖该字段：

```json
{
  "userId": "10001",
  "amount": 99,
  "timestamp": "20260618010924"
}
```

支持的时间格式：

```text
unix              # 秒级时间戳，例如 1781716164
unix_ms           # 毫秒级时间戳
YYYYMMDDHHMMSS    # 年月日时分秒，例如 20260618010924
YYYYMMDDMMSS      # 年月日分秒，例如 202606180109
YYYY-MM-DD HH:mm:SS
YYYY/MM/DD HH:mm:SS
```

说明：

- `HH` 表示小时。
- `mm` 表示分钟。
- `SS` 表示秒。
- 用户示例中的 `YYYYMMDDMMSS` 也已兼容，但如果需要小时，建议使用 `YYYYMMDDHHMMSS`。

### 示例：HMAC-SHA256 写入请求头

配置：

```text
Enable signature: checked
Method: HMAC-SHA256 Hex
Target: Header
Secret: test-secret
Header: X-Signature
Content Template:
{{method}}
{{path}}
{{body}}
Params JSON:
{}
```

请求发送前会自动生成签名，并写入：

```text
X-Signature: <generated-signature>
```

### 示例：Bearer Token

配置：

```text
Enable signature: checked
Method: Bearer Token
Target: Header
Secret: abc123
Header: Authorization
```

最终请求头会包含：

```text
Authorization: Bearer abc123
```

### 示例：签名写入请求体

请求体：

```json
{
  "userId": "10001",
  "amount": 99
}
```

签名配置：

```text
Target: Body JSON Field
Body Field: sign
```

发送前请求体会变成：

```json
{
  "userId": "10001",
  "amount": 99,
  "sign": "<generated-signature>"
}
```

### 自定义签名方法

在 [signature_methods.py](C:/MyProgram/Code/MyCode/Codex/code-test-stub/signature_methods.py) 中添加函数：

```python
def custom_demo(context):
    content = str(context["content"])
    secret = str(context["secret"])
    return secret + ":" + content
```

然后注册到 `SIGNATURE_METHODS`：

```python
SIGNATURE_METHODS["custom_demo"] = SignatureMethod(
    "custom_demo",
    "Custom Demo",
    "Example custom signature.",
    custom_demo,
)
```

重启服务后，Web 页面会在签名方法下拉框中显示该方法。

## 模拟被调用方

模拟被调用方用于定义 mock 接口。每条 mock 规则包含：

- `Method`：GET 或 POST。
- `Path`：mock 路径，例如 `/users`。
- `Status`：响应状态码，例如 `200`、`400`、`500`。
- `Enabled`：是否启用规则。
- `Response Headers JSON`：响应头。
- `Response Body`：响应体模板。
- `Pipeline`：收到请求后需要继续调用的下游接口流水线。

### 示例：创建 GET mock

配置：

```text
Method: GET
Path: /users
Status: 200
Response Headers:
{
  "Content-Type": "application/json"
}
Response Body:
{
  "users": [
    {
      "id": 1,
      "name": "Alice"
    }
  ],
  "query": {{mock.query}}
}
```

访问：

```text
http://127.0.0.1:8765/mock/users?page=1
```

响应：

```json
{
  "users": [
    {
      "id": 1,
      "name": "Alice"
    }
  ],
  "query": {
    "page": [
      "1"
    ]
  }
}
```

### 示例：创建 POST mock

配置：

```text
Method: POST
Path: /orders
Status: 200
Response Headers:
{
  "Content-Type": "application/json"
}
Response Body:
{
  "orderId": "MOCK-{{request_id}}",
  "request": {{mock.body_json}}
}
```

请求：

```http
POST http://127.0.0.1:8765/mock/orders
Content-Type: application/json

{
  "sku": "A001",
  "count": 2
}
```

响应中会带回请求体解析后的 JSON。

## Mock 响应模板变量

响应体、流水线 URL、流水线请求头、流水线请求体中都可以使用模板变量。

常用 mock 请求变量：

```text
{{mock.method}}          # 当前 mock 收到的请求方法
{{mock.path}}            # 当前 mock 路径，不含 /mock 前缀
{{mock.query}}           # query 参数对象
{{mock.query.id.0}}      # query 中 id 的第一个值
{{mock.headers}}         # 请求头对象
{{mock.headers.X-Token}} # 指定请求头
{{mock.body}}            # 原始请求体字符串
{{mock.body_json}}       # JSON 请求体对象
{{mock.body_json.userId}}# 请求体中的 userId
{{mock.timestamp}}       # 当前时间戳
{{mock.request_id}}      # 本次 mock 请求生成的 request id
```

为了兼容早期写法，也保留了短变量：

```text
{{method}}
{{path}}
{{query}}
{{headers}}
{{body}}
{{timestamp}}
{{request_id}}
{{link_result}}
```

新规则建议优先使用 `mock.*`、`steps.*`、`last.*` 这类清晰命名。

## Mock 流水线

Mock 流水线用于在 mock 返回最终响应前，继续调用其他接口。

每个调用步骤包含：

- `Enabled`：是否启用该步骤。
- `Name`：步骤名称，用于后续模板引用。
- `Stage`：执行阶段。
- `Method`：GET 或 POST。
- `URL`：下游接口地址，可使用模板变量。
- `Headers JSON`：下游请求头，可使用模板变量。
- `Body`：下游请求体，可使用模板变量。
- `Signature JSON`：该下游请求的签名配置。

### 流水线步骤的 Signature JSON 如何配置

流水线步骤中的 `Signature JSON` 和模拟调用方使用的是同一套签名能力，底层都会走相同的签名逻辑。

也就是说，流水线步骤支持：

- 通过 `contentTemplate` 组装签名原文
- 按请求体字段顺序组装签名原文
- 发送前向请求体写入时间戳
- 把签名写入请求头
- 把签名写入请求体指定字段
- 使用内置签名方法或后端新增的自定义签名方法

一个完整的 `Signature JSON` 结构如下：

```json
{
  "enabled": true,
  "secret": "test-secret",
  "header": "X-Signature",
  "methodId": "hmac_sha256_hex",
  "target": "header",
  "bodyField": "signature",
  "contentTemplate": "{{method}}\n{{path}}\n{{body}}",
  "params": {},
  "bodyFields": {
    "enabled": false,
    "fields": [],
    "separator": "&",
    "itemTemplate": "{{key}}={{value}}",
    "skipMissing": false
  },
  "timestamp": {
    "enabled": false,
    "field": "timestamp",
    "format": "unix"
  }
}
```

字段说明：

- `enabled`：是否启用签名。
- `secret`：签名密钥。
- `header`：当 `target=header` 时，签名写入哪个请求头。
- `methodId`：签名算法，例如 `hmac_sha256_hex`、`md5_hex`、`bearer_token`。
- `target`：签名写入位置，可选 `header` 或 `body`。
- `bodyField`：当 `target=body` 时，签名写入请求体中的哪个字段，支持点路径，例如 `sign.value`。
- `contentTemplate`：签名原文模板。
- `params`：自定义额外参数，可配合 `{{param:name}}` 一起使用。
- `bodyFields`：启用后，改为按请求体字段组装签名原文。
- `timestamp`：启用后，先把当前时间写入请求体，再进行签名。

### 流水线步骤签名示例：通过模板签名

假设一个流水线步骤要调用：

```text
POST http://127.0.0.1:8765/mock/pay
```

步骤请求体：

```json
{
  "userId": "10001",
  "amount": 99
}
```

如果签名规则是：

```text
METHOD + "\n" + PATH_WITH_QUERY + "\n" + BODY
```

则 `Signature JSON` 可以写成：

```json
{
  "enabled": true,
  "secret": "test-secret",
  "header": "X-Signature",
  "methodId": "hmac_sha256_hex",
  "target": "header",
  "bodyField": "signature",
  "contentTemplate": "{{method}}\n{{path}}\n{{body}}",
  "params": {},
  "bodyFields": {
    "enabled": false,
    "fields": [],
    "separator": "&",
    "itemTemplate": "{{key}}={{value}}",
    "skipMissing": false
  },
  "timestamp": {
    "enabled": false,
    "field": "timestamp",
    "format": "unix"
  }
}
```

这样签名会写入请求头：

```text
X-Signature: <generated-signature>
```

### 流水线步骤签名示例：仅按请求体字段组装签名原文

可以，完全支持。

如果你希望流水线步骤像模拟调用方一样，不使用 `contentTemplate`，而是只从请求体里抽取指定字段、按固定顺序拼接后再签名，那么只需要启用 `bodyFields.enabled`。

例如步骤请求体：

```json
{
  "userId": "10001",
  "amount": 99,
  "currency": "CNY"
}
```

要求签名原文为：

```text
userId=10001&amount=99&currency=CNY
```

则 `Signature JSON` 可以配置为：

```json
{
  "enabled": true,
  "secret": "test-secret",
  "header": "X-Signature",
  "methodId": "md5_hex",
  "target": "header",
  "bodyField": "signature",
  "contentTemplate": "{{method}}\n{{path}}\n{{body}}",
  "params": {},
  "bodyFields": {
    "enabled": true,
    "fields": ["userId", "amount", "currency"],
    "separator": "&",
    "itemTemplate": "{{key}}={{value}}",
    "skipMissing": false
  },
  "timestamp": {
    "enabled": false,
    "field": "timestamp",
    "format": "unix"
  }
}
```

注意：

- 只要 `bodyFields.enabled=true`，就会优先使用字段组装结果作为签名原文。
- 这时 `contentTemplate` 虽然还保留在配置里，但不会参与实际签名。

### 流水线步骤签名示例：只拼接字段值

如果接口只要求按值拼接，不要字段名，例如：

```text
10001|99|CNY
```

则可以写成：

```json
{
  "enabled": true,
  "secret": "test-secret",
  "header": "X-Signature",
  "methodId": "sha256_hex",
  "target": "header",
  "bodyField": "signature",
  "contentTemplate": "{{method}}\n{{path}}\n{{body}}",
  "params": {},
  "bodyFields": {
    "enabled": true,
    "fields": ["userId", "amount", "currency"],
    "separator": "|",
    "itemTemplate": "{{value}}",
    "skipMissing": false
  },
  "timestamp": {
    "enabled": false,
    "field": "timestamp",
    "format": "unix"
  }
}
```

### 流水线步骤签名示例：先写时间戳，再参与字段签名

如果下游接口要求请求体中必须有时间戳，并且签名时也要包含该字段，可以这样配置：

请求体原始内容：

```json
{
  "userId": "10001",
  "amount": 99
}
```

`Signature JSON`：

```json
{
  "enabled": true,
  "secret": "test-secret",
  "header": "X-Signature",
  "methodId": "hmac_sha256_hex",
  "target": "header",
  "bodyField": "signature",
  "contentTemplate": "{{method}}\n{{path}}\n{{body}}",
  "params": {},
  "bodyFields": {
    "enabled": true,
    "fields": ["userId", "amount", "timestamp"],
    "separator": "&",
    "itemTemplate": "{{key}}={{value}}",
    "skipMissing": false
  },
  "timestamp": {
    "enabled": true,
    "field": "timestamp",
    "format": "YYYYMMDDHHMMSS"
  }
}
```

发送顺序是：

1. 先把当前时间写入请求体的 `timestamp` 字段
2. 再按 `userId, amount, timestamp` 顺序组装签名原文
3. 最后调用配置的签名算法生成签名

如果当前时间是 `20260618010924`，则参与签名的原文为：

```text
userId=10001&amount=99&timestamp=20260618010924
```

### 流水线步骤签名示例：把签名写入请求体

如果下游接口不要求把签名写到请求头，而是要求写到请求体，例如：

```json
{
  "userId": "10001",
  "amount": 99,
  "sign": {
    "value": "..."
  }
}
```

则可以把 `target` 改成 `body`，并设置 `bodyField`：

```json
{
  "enabled": true,
  "secret": "test-secret",
  "header": "X-Signature",
  "methodId": "hmac_sha256_hex",
  "target": "body",
  "bodyField": "sign.value",
  "contentTemplate": "{{method}}\n{{path}}\n{{body}}",
  "params": {},
  "bodyFields": {
    "enabled": true,
    "fields": ["userId", "amount"],
    "separator": "&",
    "itemTemplate": "{{key}}={{value}}",
    "skipMissing": false
  },
  "timestamp": {
    "enabled": false,
    "field": "timestamp",
    "format": "unix"
  }
}
```

最终发送前，请求体会自动变成：

```json
{
  "userId": "10001",
  "amount": 99,
  "sign": {
    "value": "<generated-signature>"
  }
}
```

### 串行与并行规则

```text
stage 小的先执行。
stage 相同的步骤并行执行。
stage 大的步骤可以引用 stage 小的步骤结果。
```

例如：

```text
stepA stage=1
stepB stage=1
stepC stage=2
```

执行顺序为：

```text
stepA 与 stepB 并行执行
等待 stepA 和 stepB 都完成
再执行 stepC
```

### 流水线结果变量

```text
{{steps.login.response.status}}
{{steps.login.response.body.raw}}
{{steps.login.response.body.value.token}}
{{steps.login.request.url}}
{{last.response.body.raw}}
{{results.0.response.status}}
```

说明：

- `steps.<name>`：按步骤名称引用，最稳定，推荐使用。
- `last`：最后完成的步骤。
- `results.<index>`：按完成顺序排列。并行场景下完成顺序不一定固定，不推荐作为稳定引用。

### 示例：串行调用，后一步使用前一步 token

目标：

1. Mock `/main` 收到请求。
2. 第一步调用 `/mock/token` 获取 token。
3. 第二步调用 `/mock/profile`，把 token 放入请求头。
4. `/main` 返回聚合结果。

先创建 token mock：

```text
Method: GET
Path: /token
Response Body:
{
  "token": "token-{{mock.query.userId.0}}"
}
```

再创建 profile mock：

```text
Method: POST
Path: /profile
Response Body:
{
  "userId": "{{mock.body_json.userId}}",
  "auth": "{{mock.headers.X-Auth}}"
}
```

最后创建 main mock：

```text
Method: POST
Path: /main
Response Body:
{
  "token": "{{steps.getToken.response.body.value.token}}",
  "profile": {{steps.getProfile.response.body.raw}}
}
```

在 `Pipeline` 中添加两个步骤。

步骤 1：

```text
Name: getToken
Stage: 1
Method: GET
URL: http://127.0.0.1:8765/mock/token?userId={{mock.body_json.userId}}
Headers:
{}
Body:

Signature JSON:
{
  "enabled": false
}
```

步骤 2：

```text
Name: getProfile
Stage: 2
Method: POST
URL: http://127.0.0.1:8765/mock/profile
Headers:
{
  "Content-Type": "application/json",
  "X-Auth": "{{steps.getToken.response.body.value.token}}"
}
Body:
{
  "userId": "{{mock.body_json.userId}}"
}
Signature JSON:
{
  "enabled": false
}
```

请求：

```http
POST http://127.0.0.1:8765/mock/main
Content-Type: application/json

{
  "userId": "10001"
}
```

最终响应示例：

```json
{
  "token": "token-10001",
  "profile": {
    "userId": "10001",
    "auth": "token-10001"
  }
}
```

### 示例：并行调用，聚合多个接口结果

目标：

1. Mock `/dashboard` 收到请求。
2. 并行调用 `/mock/user` 和 `/mock/orders`。
3. 返回聚合结果。

`/dashboard` 响应体：

```json
{
  "user": {{steps.getUser.response.body.raw}},
  "orders": {{steps.getOrders.response.body.raw}}
}
```

流水线步骤 1：

```text
Name: getUser
Stage: 1
Method: GET
URL: http://127.0.0.1:8765/mock/user?id={{mock.query.userId.0}}
Headers:
{}
Body:

Signature JSON:
{
  "enabled": false
}
```

流水线步骤 2：

```text
Name: getOrders
Stage: 1
Method: GET
URL: http://127.0.0.1:8765/mock/orders?userId={{mock.query.userId.0}}
Headers:
{}
Body:

Signature JSON:
{
  "enabled": false
}
```

因为两个步骤都是 `Stage: 1`，所以会并行执行。

## JSON 格式化

Web 页面中的多个文本区域提供 `Format JSON` 按钮：

- 请求头
- 请求体
- 签名参数
- mock 响应头
- mock 响应体
- 流水线步骤请求头
- 流水线步骤请求体
- 流水线步骤签名 JSON

注意：

- 格式化要求内容是严格 JSON。
- 如果响应体中包含未加引号的模板变量，例如 `{{mock.query}}`，可能不是严格 JSON。
- 建议先写标准 JSON 并格式化，再手动加入模板变量。

## 本地数据文件

运行时数据保存在：

```text
data/profiles.json
data/mock_rules.json
```

说明：

- `profiles.json` 保存模拟调用方的请求档案。
- `mock_rules.json` 保存 mock 规则和流水线步骤。
- 文件会在首次运行时自动创建。
- 如果 JSON 文件损坏，程序会自动备份为 `.broken-<timestamp>` 并重新创建默认文件。

## 常见问题

### 1. 为什么 mock 路径要写 `/users`，访问时却是 `/mock/users`？

规则里只填写业务路径，例如：

```text
/users
```

实际访问时统一加 `/mock` 前缀：

```text
http://127.0.0.1:8765/mock/users
```

这样可以区分 Web/API 路由和 mock 路由。

### 2. 并行步骤之间能互相引用结果吗？

不建议。相同 stage 的步骤是并行执行的，彼此没有确定的先后关系。

如果步骤 B 依赖步骤 A，请把 B 的 `stage` 设置为比 A 更大：

```text
A stage=1
B stage=2
```

### 3. 为什么推荐使用 `steps.<name>` 而不是 `results.<index>`？

`steps.<name>` 按步骤名称引用，稳定可读。

`results.<index>` 按完成顺序排列，并行调用时完成顺序可能变化。

### 4. POST 请求体不是 JSON 可以吗？

可以。`{{mock.body}}` 会返回原始请求体字符串。

但如果要使用：

```text
{{mock.body_json.xxx}}
```

请求体必须是合法 JSON。

### 5. 如何让下游接口请求也带签名？

在流水线步骤的 `Signature JSON` 中配置签名即可。它和模拟调用方使用的是同一套签名能力。

如果你只想“按请求体字段组装签名原文”，也是支持的，只需要把 `bodyFields.enabled` 设为 `true`。

基础示例：

```json
{
  "enabled": true,
  "secret": "test-secret",
  "header": "X-Signature",
  "methodId": "hmac_sha256_hex",
  "target": "header",
  "bodyField": "signature",
  "contentTemplate": "{{method}}\n{{path}}\n{{body}}",
  "params": {},
  "bodyFields": {
    "enabled": false,
    "fields": [],
    "separator": "&",
    "itemTemplate": "{{key}}={{value}}",
    "skipMissing": false
  },
  "timestamp": {
    "enabled": false,
    "field": "timestamp",
    "format": "unix"
  }
}
```

该步骤发起下游请求前会自动完成签名。更详细的示例请看前面的“流水线步骤的 Signature JSON 如何配置”。

## 开发与验证

检查 Python 语法：

```powershell
python -m py_compile app.py caller.py mock_server.py stub_core.py signature_methods.py
```

如果本机安装了 Node.js，也可以检查前端脚本语法：

```powershell
node --check static\app.js
```
