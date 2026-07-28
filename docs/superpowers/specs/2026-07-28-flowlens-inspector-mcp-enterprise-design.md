# FlowLens Inspector MCP 企业级接入设计

> 日期：2026-07-28
>
> 状态：讨论稿已确认，待书面审核后进入实施计划
> 适用分支：`codex/runlens-agentops`

## 1. 背景

FlowLens 已经能够把 DeerFlow Agent Runtime 中的原始运行事件持久化，并派生出 Timeline、Metrics 和确定性 Diagnostics。当前这些能力主要通过 AgentOps API 和 Dashboard 提供给开发者，但 Agent 本身无法以受控方式查询这些诊断信息。

本设计新增一个独立的 **FlowLens Inspector MCP Server**，使 DeerFlow Agent 可以通过标准 MCP 工具查询 Run、Timeline 和 Diagnostics，并结合一个真实的事故调查 Skill 完成故障分析。

本次实现不采用仅适合单机演示的 `stdio + 直读 SQLite` 方案，而采用可独立部署的 Streamable HTTP 服务、短期访问令牌、Scope 权限、用户与租户隔离、Gateway 二次鉴权、审计和故障降级。

## 2. 目标

### 2.1 功能目标

1. 提供五个只读 MCP 工具：
   - `health_check`
   - `list_runs`
   - `get_run_diagnostics`
   - `get_timeline_window`
   - `compare_runs`
2. 允许模型通过 MCP 查询当前用户有权访问的 FlowLens 数据。
3. 提供 `flowlens-incident-response` Skill，指导模型按标准流程调查 Agent 故障。
4. 让 MCP 调用自身也进入 FlowLens Timeline，形成可递归观测的完整链路。
5. 同时支持 SQLite 本地开发配置和 PostgreSQL + Redis 企业部署配置。

### 2.2 工程目标

1. MCP Server 与 DeerFlow Gateway 独立部署、职责清晰。
2. 使用 Streamable HTTP，不依赖本地子进程生命周期。
3. 使用短期 JWT、非对称签名、JWKS、Audience 和 Scope。
4. 在 MCP 层和 Gateway 层分别完成认证与授权。
5. 提供分页、超时、有限重试、限流、并发隔离、熔断和显式降级。
6. 提供结构化审计、服务指标、链路标识和安全脱敏。
7. 通过单元、契约、集成、安全、故障注入和真实模型测试验收。

### 2.3 学习目标

用户在实施过程中应能够解释并亲手验证：

1. MCP Client 如何发现和调用远程工具。
2. Streamable HTTP 与 `stdio` 传输的边界。
3. Runtime 如何安全地把用户身份委托给 MCP Server。
4. Scope、所有权检查和租户隔离如何共同防止越权。
5. Skill 如何提供调查方法，MCP 如何提供可执行能力。
6. MCP 调用如何转换为 ToolMessage 并重新进入 Agent Loop。
7. 企业服务如何处理超时、重试、限流、熔断和审计。

## 3. 非目标

本次不实现：

1. 修改、删除或回滚 Run 的写操作。
2. 通过 MCP 读取完整 Prompt、Memory、附件正文或工具密钥。
3. 在 MCP Server 内再次调用 LLM 进行不确定归因。
4. 完整事故工单、告警通知或值班系统。
5. 外部 OIDC 平台的管理控制台。系统仅实现标准验证接口和可替换配置。
6. 未经实测的生产吞吐量、SLA 或真实企业用户成果。

## 4. 方案决策

### 4.1 采用方案

采用独立 Streamable HTTP MCP 服务：

- MCP Server 负责协议、认证、工具授权、输入校验和结果整形。
- Gateway 继续拥有 AgentOps 数据访问和 Run 所有权判断。
- MCP Server 通过 Gateway 只读 API 获取数据，不直接执行数据库查询。
- Gateway 和 MCP Server 独立验证同一个短期平台访问令牌。
- 本地默认使用 SQLite 和内存限流器。
- 企业 Compose Profile 使用 PostgreSQL 和 Redis。

### 4.2 未采用方案

| 方案 | 不采用原因 |
|---|---|
| `stdio + 直读 SQLite` | 无独立服务边界，绕过 Gateway 鉴权，不适合多用户 |
| 固定 API Key + 服务账号 | 无法表达最终用户身份，难以实现 Run 所有权隔离 |
| 首版直接部署完整 Keycloak | 身份平台配置会掩盖 MCP 核心学习目标；当前接口已为后续 OIDC 接入预留 |

## 5. 总体架构

```mermaid
flowchart LR
    U["用户"] --> R["DeerFlow Runtime"]
    R --> T["Gateway Token Issuer"]
    T --> R
    R --> C["MCP Client"]
    C -->|Streamable HTTP + Bearer Token| M["FlowLens Inspector MCP"]
    M --> A["认证与 Scope 校验"]
    A --> G["DeerFlow Gateway AgentOps API"]
    G --> Z["用户与租户授权"]
    Z --> Q["Run / Event / Diagnostics Repository"]
    Q --> D[("SQLite 或 PostgreSQL")]
    M --> L[("MCP Audit Store")]
    C --> J["RunJournal"]
    J --> E[("RunEventStore")]
```

关键边界：

1. 模型只决定调用哪个工具及业务参数，不能决定自己的身份。
2. MCP Client 从 Runtime Context 获取凭据，不把 Token 暴露给模型。
3. MCP Server 不相信模型传入的 `user_id` 或 `tenant_id`。
4. Gateway 不相信 MCP 自行声明的身份，而是再次验证 Access Token。
5. MCP Client 负责把 `mcp.*` 生命周期事件写入当前 RunJournal。
6. MCP Server 负责写独立安全审计，不把安全审计混入业务 Timeline。

## 6. 服务与代码边界

新增独立 Python Workspace Package：

```text
backend/packages/flowlens-inspector-mcp/
├── pyproject.toml
└── flowlens_inspector_mcp/
    ├── server.py
    ├── settings.py
    ├── auth/
    │   ├── principal.py
    │   ├── verifier.py
    │   └── scopes.py
    ├── tools/
    │   ├── health.py
    │   ├── runs.py
    │   ├── diagnostics.py
    │   ├── timeline.py
    │   └── comparison.py
    ├── gateway_client.py
    ├── schemas.py
    ├── resilience.py
    ├── audit.py
    └── telemetry.py
```

职责约束：

- `server.py`：创建 FastMCP 应用、注册中间件和工具。
- `auth/*`：把已验证的 Token 转换为只读 `AccessPrincipal`。
- `tools/*`：进行参数校验并编排 Gateway 调用，不包含数据库访问。
- `gateway_client.py`：封装 AgentOps HTTP API、超时和错误映射。
- `resilience.py`：重试、限流、并发隔离和熔断。
- `audit.py`：记录脱敏的 append-only 安全审计。
- `telemetry.py`：指标、日志和 Trace Context。
- `schemas.py`：稳定的 MCP 输入输出模型。

## 7. MCP 工具契约

所有工具返回版本化 Pydantic Schema。结果必须有 `schema_version`、`request_id` 和 `generated_at`。

### 7.1 `health_check`

用途：检查 MCP、Gateway 和数据源是否可用。

输入：无。

输出：

- 服务版本
- MCP 状态
- Gateway 状态
- 数据源类型
- 依赖延迟
- 是否处于降级状态

该工具需要 `agentops.health.read`。容器探针 `/health/live` 和 `/health/ready` 不属于 MCP 工具。

### 7.2 `list_runs`

用途：列出当前主体有权访问的 Run。

输入：

- 可选 `thread_id`
- 可选状态
- 可选时间范围
- 可选不透明分页游标
- `limit`，默认 20，最大 100

输出：

- `run_id`
- `thread_id`
- 状态
- 开始与结束时间
- 耗时
- Token 数
- 工具、Subagent、MCP、Memory 调用摘要
- 根因摘要
- 下一页游标

### 7.3 `get_run_diagnostics`

用途：获取一次 Run 的确定性诊断。

输入：`run_id`。

输出：

- Run 状态
- `final` 或 `provisional`
- 主因
- 伴随原因
- 置信度
- 证据事件引用
- 修复建议
- 核心 Metrics

运行中的 Run 返回 `provisional`，不得伪装为最终诊断。

### 7.4 `get_timeline_window`

用途：获取 Timeline 的局部事件窗口。

输入：

- `run_id`
- 可选阶段过滤
- 可选事件类型过滤
- 可选中心事件或分页游标
- `limit`，默认 20，最大 100

输出：

- TimelineItem 列表
- 事件序号
- Span 和 Parent Span
- 状态与耗时
- 脱敏摘要
- 上一页与下一页游标

使用基于事件序号的不透明游标，不使用大偏移量分页。

### 7.5 `compare_runs`

用途：确定性对比两个已授权 Run。

输入：

- `base_run_id`
- `candidate_run_id`

输出：

- 耗时差异
- Token 差异
- 模型、工具、Subagent、MCP 和 Memory 调用差异
- 错误与回滚差异
- 根因差异
- 显著事件模式
- 完整或部分结果状态

工具不调用 LLM，不生成主观评分。

## 8. 身份、认证与授权

### 8.1 Access Token

Gateway 为 Runtime 签发短期平台访问令牌。建议载荷：

```json
{
  "iss": "deerflow-gateway",
  "sub": "user-123",
  "tenant_id": "tenant-a",
  "aud": "flowlens-platform",
  "scope": [
    "agentops.health.read",
    "agentops.runs.read",
    "agentops.timeline.read",
    "agentops.diagnostics.read",
    "agentops.runs.compare"
  ],
  "origin_run_id": "run-456",
  "azp": "deerflow-runtime",
  "jti": "unique-token-id",
  "iat": 1785000000,
  "exp": 1785000300
}
```

要求：

- 默认有效期约 5 分钟。
- MCP Credential Provider 在过期前静默续签。
- Token 只存在于运行时内存和 Authorization Header。
- Token 不进入模型消息、Checkpoint、Timeline、审计正文或普通日志。

### 8.2 签名与密钥

- 使用 `RS256` 非对称签名。
- Gateway 持有私钥。
- MCP Server 和 Gateway 通过 JWKS 公钥验证。
- Token 必须包含 `kid`，支持密钥轮换。
- 开发密钥由脚本生成并写入 Git Ignore 路径。
- 生产配置可切换到外部 OIDC Issuer 和 JWKS URL。
- JWKS 使用有界缓存；遇到未知 `kid` 时只主动刷新一次，防止恶意请求造成重复拉取。

### 8.3 Scope

| 工具 | Scope |
|---|---|
| `health_check` | `agentops.health.read` |
| `list_runs` | `agentops.runs.read` |
| `get_run_diagnostics` | `agentops.diagnostics.read` |
| `get_timeline_window` | `agentops.timeline.read` |
| `compare_runs` | `agentops.runs.compare` |

### 8.4 双重鉴权

MCP Server：

1. 验证签名、`iss`、`aud`、`iat`、`nbf`、`exp` 和 `jti` 格式。
2. 验证工具所需 Scope。
3. 生成不可变 `AccessPrincipal`。

Gateway：

1. 再次验证 Token。
2. 从 Token 提取用户和租户，不接受普通 Header 覆盖。
3. 验证目标 Run 的所有权。
4. 只返回脱敏数据。

错误语义：

- `401`：Token 缺失、无效或过期。
- `403`：身份有效但 Scope 不足。
- `404`：Run 不存在或无权访问，避免泄露资源存在性。
- `429`：触发限流。
- `503`：依赖暂时不可用。

### 8.5 传输与会话安全

- 非本地部署必须使用 HTTPS；TLS 默认在受控 Ingress/Nginx 终止。
- MCP Server 校验 `Origin` 和 `Host`，只接受配置中的精确允许列表。
- 本地开发只绑定 `localhost` 或 Docker 内部网络，不暴露到公共网卡。
- MCP Session ID 必须不可预测，并与已验证的 `AccessPrincipal` 绑定，不能跨用户复用。
- 限制请求体、响应体和单次批量参数大小，超限请求直接拒绝。
- MCP Server 发布受保护资源元数据；认证失败响应包含标准 `WWW-Authenticate` 信息。
- MCP Server 不接收浏览器 Cookie，也不启用宽泛 CORS。

## 9. 多租户数据模型

AgentOps Run 记录新增 `tenant_id`。新数据必须同时持久化：

```text
tenant_id + user_id + run_id
```

约束：

1. Repository 的用户查询接口必须显式接收 `tenant_id` 和 `user_id`。
2. Run 查询建立租户、用户和时间的组合索引。
3. RunEvent 继续以 `run_id` 归属 Run；读取事件前必须先完成 Run 授权。
4. 旧数据迁移到 `default` 租户。
5. SQLite 和 PostgreSQL 执行相同的逻辑迁移测试。
6. `mcp_audit_events` 独立保存 `tenant_id` 和 `user_id`。

## 10. 可靠性设计

### 10.1 超时

| 操作 | 默认超时 |
|---|---:|
| 建立 HTTP 连接 | 2 秒 |
| `health_check` | 3 秒 |
| `list_runs` | 5 秒 |
| Timeline 与 Diagnostics | 8 秒 |
| `compare_runs` | 10 秒 |
| 单次 MCP 工具总时限 | 12 秒 |

所有数值均可通过环境变量调整，但必须存在上限。

### 10.2 重试

- 只重试只读、幂等请求。
- 网络异常、`502`、`503`、`504` 最多重试 2 次。
- 使用指数退避和随机抖动。
- `400`、`403`、`404` 不重试。
- Token 过期时刷新后只重试一次。
- 调用方取消后立即停止重试。

### 10.3 限流与并发

限流键：

```text
tenant_id + user_id + tool_name
```

默认策略：

- 普通查询每用户每分钟 60 次。
- Timeline 每分钟 30 次。
- Run 对比每分钟 10 次。
- 单个实例最多并发处理 32 个请求。

本地使用内存实现；企业 Profile 使用 Redis 实现并执行集成测试。

### 10.4 熔断与降级

- Gateway 连续失败达到阈值后进入 `OPEN`。
- 冷却后进入 `HALF_OPEN`，仅允许探测请求。
- 探测成功后恢复 `CLOSED`。
- 降级结果必须显式包含 `status=partial` 或 `status=unavailable`。
- 不允许使用缺失数据生成完整诊断结论。

部分结果格式至少包含：

```json
{
  "status": "partial",
  "available_sections": ["metrics"],
  "missing_sections": ["diagnostics"],
  "retryable": true
}
```

## 11. 审计与可观测性

### 11.1 FlowLens 运行事件

MCP Client 在当前 RunJournal 中写入：

```text
mcp.session.start
mcp.tool.start
mcp.tool.retry
mcp.tool.end
mcp.tool.error
mcp.session.end
```

这些事件用于还原 Agent 执行链，不保存 Access Token。

### 11.2 安全审计

新增 append-only `mcp_audit_events`：

- `request_id`
- `trace_id`
- `user_id`
- `tenant_id`
- `origin_run_id`
- `tool_name`
- `target_run_id`
- `status`
- `duration_ms`
- `retry_count`
- `error_code`
- `created_at`

生产数据库账号对该表只授予 `INSERT` 和必要的受控查询权限，不授予普通业务路径 `UPDATE` 或 `DELETE`。

禁止记录：

- Access Token
- 完整 Prompt
- Memory 正文
- 工具返回正文
- 附件内容
- 密钥和数据库连接串

### 11.3 指标

服务内部指标至少包括：

- MCP 请求总数
- 各工具成功率
- P50、P95、P99 延迟
- 超时和重试次数
- 限流次数
- Gateway 错误数
- 当前并发数
- 熔断器状态

`request_id`、`trace_id` 和 `origin_run_id` 贯穿 Runtime、MCP Client、MCP Server 和 Gateway。

## 12. Skill 设计

新增：

```text
skills/public/flowlens-incident-response/
├── SKILL.md
├── references/
│   ├── diagnostic-playbook.md
│   └── output-format.md
└── evals/
    ├── trigger_eval_set.json
    └── evals.json
```

### 12.1 Skill 定位

Skill 是事故调查 SOP，不是数据源：

- Skill 决定调查顺序和输出规范。
- MCP 获取有权限约束的诊断事实。
- 模型负责工具规划和最终表达。

### 12.2 调查流程

1. 使用 `list_runs` 定位目标 Run。
2. 使用 `get_run_diagnostics` 获取初步根因。
3. 根据证据事件确定 Timeline 窗口。
4. 使用 `get_timeline_window` 获取上下文。
5. 必要时使用 `compare_runs` 对比成功基线。
6. 输出结论、证据链、影响、修复建议和不确定性。

### 12.3 Skill 约束

- 不根据缺失事件猜测根因。
- `provisional` 和 `partial` 必须明确说明。
- 关键结论引用 `run_id` 和事件序号。
- 不输出 Token、Prompt、Memory、密钥和附件正文。
- MCP 不可用时明确说明依赖失败。
- 避免无上限翻页和重复调用同一工具。

## 13. 测试策略

### 13.1 单元测试

- Pydantic 输入输出 Schema
- JWT 校验和错误 Claim
- Scope 映射
- 不透明游标
- 脱敏
- 重试分类
- 限流
- 熔断状态转换
- 审计字段白名单

### 13.2 MCP 契约测试

- `tools/list` 暴露恰好五个预期工具。
- 工具名称、描述、输入 Schema 和输出 Schema 稳定。
- 非法参数由协议层返回明确错误。

### 13.3 集成测试

- Streamable HTTP Client 到 MCP Server 的真实会话。
- MCP Server 到 Gateway 的真实 HTTP 调用。
- SQLite Fixture 下的 Run、Timeline 和 Diagnostics 查询。
- PostgreSQL 下的 Migration、分页和租户查询。
- Redis 下的跨实例限流。

### 13.4 安全测试

- 无 Token
- 过期 Token
- 错误签名
- 错误 Issuer
- 错误 Audience
- 缺少 Scope
- 跨用户 Run
- 跨租户 Run
- 超大分页参数
- 日志和审计中无密钥、Token 与正文泄漏

### 13.5 故障注入

- Gateway 连接超时
- `502`、`503`、`504`
- 重试耗尽
- 熔断开启、半开和恢复
- Redis 不可用
- PostgreSQL 不可用
- 调用方取消
- MCP Server 优雅关闭

### 13.6 Skill 与真实模型测试

CI 使用确定性输入验证 Skill 的触发和工具顺序，不依赖付费模型。

本地手工验收使用真实模型：

1. 自动加载事故调查 Skill。
2. 自动选择 FlowLens MCP 工具。
3. MCP 结果作为 ToolMessage 返回 Agent Loop。
4. 最终回答包含可核对证据。
5. AgentOps Timeline 能看到本次 MCP 调用。

## 14. Docker 与部署

新增 `flowlens-inspector-mcp` 服务。

本地默认 Profile：

- Frontend
- Gateway
- Nginx
- FlowLens Inspector MCP
- SQLite
- 内存限流器

企业验证 Profile：

- Frontend
- Gateway
- Nginx
- FlowLens Inspector MCP
- PostgreSQL
- Redis

容器要求：

- 非 root 用户运行。
- `/health/live` 和 `/health/ready`。
- 启动失败时不进入 Ready。
- 关闭时停止接收新请求并等待正在执行的查询。
- CPU 和内存限制可配置。
- 私钥和数据库凭据通过环境变量或 Secret 挂载。
- MCP 服务默认仅暴露在 Docker 内部网络，由 Gateway 或 Nginx 控制入口。

## 15. 性能验证

新增：

```text
scripts/seed_agentops_runs.py
scripts/benchmark_inspector_mcp.py
```

脚本测量：

- P50、P95、P99 延迟
- 每秒请求数
- Timeline 游标分页
- SQLite 与 PostgreSQL 差异
- 并发下的限流和熔断

第一次基准测试产生可复现基线。受控基准环境中的独立性能任务对超过基线 20% 的退化发出失败或告警；普通开发机测试不以易波动的绝对延迟作为硬门槛。README 只记录实际测量结果和测试环境，不预先承诺生产 SLA。

## 16. 验收场景

### 16.1 正常调查

用户要求 Agent 分析最近一次 Run。Agent 加载 Skill，调用 `list_runs`、`get_run_diagnostics` 和必要的 Timeline 工具，输出带证据的报告。

### 16.2 故障调查

通过可控 Fixture 或真实 Agent 操作产生 Tool Error/Timeout。Agent 自动定位主因、相关事件和修复建议。

### 16.3 Run 对比

Agent 对比一个成功 Run 和一个失败/退化 Run，输出 Metrics 与事件模式差异，不使用主观评分。

### 16.4 安全验证

使用错误 Scope、其他用户或其他租户的 `run_id` 调用工具，服务分别返回 `403` 或不泄露存在性的 `404`。

### 16.5 自观测闭环

一次诊断请求的 Timeline 中能够看到 MCP Session、Tool Start、Retry/End/Error，并通过 `request_id` 关联到 MCP 审计。

## 17. 完成标准

只有同时满足以下条件，功能才视为完成：

1. 五个工具通过 MCP 契约测试。
2. Streamable HTTP 全链路在 Docker 中运行。
3. JWT、Scope、用户和租户隔离测试通过。
4. SQLite 和 PostgreSQL 数据路径均通过集成测试。
5. Redis 跨实例限流路径通过企业 Profile 验证。
6. 超时、重试、熔断和部分降级通过故障注入测试。
7. MCP 审计中不存在敏感正文或 Token。
8. Skill 触发、工具选择和报告格式通过测试。
9. 真实模型能够完成至少一次正常调查和一次故障调查。
10. AgentOps Timeline 能完整显示 MCP 调用事件。
11. README 提供架构、配置、启动、验证和演示说明。
12. 所有新增性能声明均有脚本输出和测试环境作为证据。

## 18. 对外表述边界

完成后可以表述：

> 设计并实现独立的 Streamable HTTP MCP 诊断服务，通过短期 JWT、Scope、JWKS、用户/租户隔离与 Gateway 双重鉴权，向 Agent 提供 Run、Timeline、Diagnostics 和 Run 对比能力；结合事故调查 Skill、审计、限流、重试、熔断及 Docker 多数据源配置，完成本地真实模型端到端和故障注入验证。

不得表述：

- 已服务真实企业客户。
- 已承载未经测试的生产并发量。
- 已达到没有证据的 SLA。
- 已部署完整外部 OIDC 平台。
- 规则诊断能够覆盖所有 Agent 故障。

## 19. 标准参考

- MCP Transports：<https://modelcontextprotocol.io/specification/2025-03-26/basic/transports>
- MCP Authorization：<https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization>
- MCP Python SDK：<https://github.com/modelcontextprotocol/python-sdk>
