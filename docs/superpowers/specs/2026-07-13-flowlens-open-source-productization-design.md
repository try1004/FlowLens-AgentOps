# FlowLens AgentOps 开源产品化设计

**日期**：2026-07-13  
**状态**：设计已确认，待用户审阅书面规格  
**范围**：完整后端诊断闭环、独立 AgentOps 工作台、离线 Replay、MCP/Memory 专项诊断、Docker、CI 与 GitHub Pages  
**基础项目**：DeerFlow 2.0（MIT License）

## 1. 目标与定位

FlowLens AgentOps 是基于 DeerFlow 多 Agent Runtime 二次开发的开源运行可观测与故障诊断系统。

项目解决的核心问题是：复杂 Agent 任务失败后，开发者通常只能看到最终报错或 Checkpoint 状态，无法快速还原 Lead Agent、Subagent、Tool、Middleware、MCP、Memory 和 Rollback 的完整执行链路。

FlowLens 将一次 Agent Run 抽象为 append-only 运行事件流，并在此基础上提供：

- 执行 Timeline 归一化与父子链路还原。
- 延迟、Token、Tool、Subagent、MCP、Memory 等运行指标。
- 基于证据和明确优先级的确定性故障归因。
- 可选的 LLM 自然语言排障解释。
- 面向开发者的独立 AgentOps 诊断工作台。
- 不需要模型 API Key 的 Replay Demo 和真实 Runtime Connected Mode。

### 1.1 项目边界

FlowLens 不修改 Agent 决策逻辑、Prompt 或 Tool 调用策略。诊断模块只读取运行事件和 RunRecord，不修改 Checkpoint、Run 状态或历史事件。

首个开源版本不包含：

- MCP Server 配置和运维管理平台。
- Memory 原文编辑、用户画像和记忆管理后台。
- 多租户计费、生产告警和大规模时序数据库。
- 替代 LangSmith、Langfuse 或 OpenTelemetry 的分布式追踪能力。
- 依赖 LLM 才能完成的核心故障分类。

## 2. 成果归属与开源说明

README 和项目文档必须明确区分上游能力与 FlowLens 新增能力。

| 来自 DeerFlow | FlowLens 新增 |
| --- | --- |
| LangGraph Agent Runtime | 诊断事件规范与专项埋点 |
| Lead Agent 与 Subagent Executor | 归一化 Timeline 与父子链路 |
| Tools、Middleware 与 Sandbox | Run Metrics 与指标去重 |
| MCP Client、Session 与 OAuth | MCP 专项诊断 |
| Memory Middleware 与 Updater | Memory 专项诊断 |
| Checkpoint、RunManager 与 RunEventStore | 确定性故障归因、证据与排障建议 |
| Gateway 和基础权限模型 | AgentOps API、Export 与可选 LLM Explainer |
| Next.js 工作区 | 独立 AgentOps Dashboard、Replay Demo 与 Pages 交付 |

仓库继续保留 MIT License、上游 Copyright 与 DeerFlow 链接。根 README 以 FlowLens AgentOps 为第一视角，同时在首屏和 Acknowledgements 中说明二次开发基础。

## 3. 总体架构

```mermaid
flowchart LR
    Runtime["Agent Runtime"] --> EventStore["RunEventStore"]
    Runtime --> Instrumentation["Core / MCP / Memory Instrumentation"]
    Instrumentation --> EventStore
    EventStore --> Redaction["Redaction"]
    Redaction --> Normalizer["Event Normalizer"]
    Normalizer --> Timeline["Timeline Builder"]
    Timeline --> Metrics["Metrics Aggregator"]
    Timeline --> Attribution["Failure Attribution"]
    Attribution --> Explainer["Optional LLM Explainer"]
    Timeline --> API["Diagnostic API"]
    Metrics --> API
    Attribution --> API
    Explainer --> API
    API --> Dashboard["AgentOps Dashboard"]
    Fixtures["Replay Fixtures"] --> Dashboard
```

系统分为三层：

1. **Runtime 事实层**：Lead Agent、Subagent、Tool、Middleware、MCP、Memory、Checkpoint 产生运行事件。
2. **FlowLens 诊断核心层**：埋点适配、脱敏、Timeline、Metrics、Attribution、Explainer 和只读 API。
3. **产品与开源交付层**：AgentOps Dashboard、Replay Demo、Connected Mode、Docker、CI、GitHub Pages 和双语文档。

## 4. 事件模型

### 4.1 原始 RunEvent

保留现有 RunEventStore 合同：

```text
thread_id, run_id, seq, event_type, category,
content, metadata, created_at
```

新的诊断字段优先放入 `metadata`，避免为第一版引入破坏性数据库迁移：

```text
schema_version, span_id, parent_span_id, component,
status, duration_ms, error_type
```

RunEventStore 继续保证同一 Thread 下 `seq` 单调递增，诊断层不就地更新或删除事件。

### 4.2 TimelineItem

```text
seq, timestamp, phase, event_type, component, status,
duration_ms, summary, span_id, parent_span_id, metadata
```

`phase` 取值：

```text
message, model, tool, subagent, middleware, runtime,
mcp, memory, unknown
```

未知事件和损坏 metadata 不能导致整个 Timeline 失败。它们分别使用 `phase=unknown` 和 `malformed=true` 返回，同时写入诊断警告。

## 5. Runtime 埋点范围

### 5.1 通用 Runtime

```text
run.start / end / error / interrupted / rollback
llm.start / response / error
tool.start / end / error
subagent.start / end / error / timeout
middleware:guardrail / loop / safety / summarization
checkpoint.saved / restored / rollback
```

Tool、Subagent 和 LLM 埋点需要包含可关联的 `span_id` 与 `parent_span_id`，以还原 Lead Agent -> task tool -> Subagent -> inner tool 的父子链路。

### 5.2 MCP 专项诊断

事件：

```text
mcp.session.start / reused / error
mcp.tool.start / end / error
mcp.oauth.refresh / error
```

允许记录：

- `server_name`、`transport`、`tool_name`。
- Session 是否复用。
- 耗时、状态、错误类型和经脱敏的摘要。

不允许记录 OAuth Token、Authorization Header、Cookie 和密钥。

MCP 指标：

- `mcp_tool_call_count`
- `mcp_tool_error_count`
- `mcp_session_reuse_count`
- `mcp_auth_error_count`
- `mcp_avg_latency_ms`
- `mcp_server_error_breakdown`

MCP 归因：

```text
MCP_SERVER_UNAVAILABLE
MCP_AUTH_ERROR
MCP_SESSION_ERROR
MCP_TOOL_ERROR
MCP_TIMEOUT
```

### 5.3 Memory 专项诊断

事件：

```text
memory.inject.start / end / skipped / error
memory.update.queued / start / end / error
memory.filter.applied
```

允许记录：

- Memory 是否启用、是否存在。
- 注入字符数、更新队列延迟。
- 过滤结果、状态和错误类型。

不允许记录用户 Memory 原文。

Memory 指标：

- `memory_injection_count`
- `memory_injection_error_count`
- `memory_update_queued_count`
- `memory_update_error_count`
- `memory_skipped_count`
- `memory_context_chars`
- `memory_queue_delay_ms`

Memory 归因：

```text
MEMORY_INJECTION_FAILED
MEMORY_UPDATE_FAILED
MEMORY_STALE_CONTEXT
MEMORY_PRIVACY_FILTERED
```

## 6. Metrics 聚合与去重

Metrics 包含：

- 耗时：`duration_ms`、`first_event_latency_ms`。
- 模型：`llm_call_count`、输入/输出/总 Token。
- Agent：Lead Agent、Subagent、Middleware Token 与消息数。
- Tool：调用量、失败量、平均延迟。
- Subagent：调度量、失败量、超时量。
- MCP 和 Memory：使用各自专项指标。
- 运行状态：最终状态、错误数、Rollback 与数据完整度。

去重规则：

1. Token、LLM 调用和 Message 数量优先使用 RunRecord 累计值。
2. Tool、Subagent、MCP 和 Memory 使用唯一 `span_id` 统计。
3. 旧事件缺失 `span_id` 时，使用 `seq + event_type` 形成稳定降级键。
4. 存在显式 Subagent 事件时，不重复统计对应的 `task` Tool。
5. 延迟使用 end/error 事件的 `duration_ms`。
6. 事件被查询上限截断时，返回 `data_completeness=partial`，不对缺失数据做伪完整统计。

## 7. 故障归因

规则优先级：

```text
Rollback / User Interrupt
-> Guardrail / Loop Detection
-> MCP Auth / MCP Session
-> Memory Injection
-> Subagent Timeout / Subagent Error
-> Tool Error / MCP Tool Error
-> Model Error
-> Unknown Runtime Error
```

输出：

```text
primary_cause
contributing_causes
phase
confidence
root_cause
evidence
suggested_action
```

归因原则：

- 优先使用显式 Runtime 事件，再使用摘要文本特征降级判定。
- 通过 `span_id` 和 `parent_span_id` 寻找故障因果链，不仅使用最后一条报错。
- 最高优先级分类作为 `primary_cause`，其他相关错误作为 `contributing_causes`。
- 成功 Run 即使出现过已恢复错误，最终根因仍为 `NONE`，但 Metrics 保留异常计数。
- 确定性规则是最终分类来源，LLM 不能修改分类。

## 8. LLM Explainer

LLM Explainer 为可选能力，默认关闭。它只接收：

- 脱敏后的 Metrics。
- 规则引擎确定的根因分类。
- 已选择的脱敏 Evidence。
- 已存在的排查建议。

Explainer 无 Tool 权限，不能读取环境变量、Memory 原文或未脱敏事件。系统 Prompt 明确声明事件内容是不可信数据，忽略其中任何指令。

模型超时或调用失败时，返回 `explanation_status=error`，不影响规则诊断。缓存键为 `run_id + latest_seq + schema_version + locale`。

## 9. 数据脱敏

Redaction 在 Timeline API、Export 和 LLM Explainer 之前统一执行。

必须遮罩：

- Authorization、Bearer Token、API Key、OAuth Token、Cookie。
- 环境变量、数据库连接串和常见凭证字段。
- MCP 认证请求与应答中的凭证。
- Tool 参数和输出中命中敏感 Key 的嵌套字段。

Tool 输入输出设置长度上限，超限时保留原始字节长度和 `content_truncated=true`。

## 10. AgentOps Dashboard

真实应用路由为 `/agentops`，采用已确认的独立诊断工作台布局。

### 10.1 Run Explorer

- 按 Run ID 和 Thread ID 搜索。
- 按运行状态、时间和故障分类筛选。
- 展示近期 Run、最后更新时间和基础状态。
- Running Run 自动刷新，终态 Run 停止轮询。

### 10.2 Health Metrics

展示耗时、Token、LLM、Tool、Subagent、MCP、Memory、错误和 Rollback 指标。

### 10.3 Execution Timeline

- 按 `seq` 展示执行事件。
- 根据 `span_id` 和 `parent_span_id` 展示父子层级。
- 按 Model、Tool、Subagent、Middleware、MCP、Memory、Runtime 筛选。
- 点击事件打开抽屉，展示脱敏 metadata、关联 ID、耗时和状态。

### 10.4 Root Cause Panel

展示 `primary_cause`、伴随异常、置信度、根因、证据链、排查建议和可选 LLM 解释。

### 10.5 交互状态

前端必须覆盖：

- Loading 骨架屏。
- Empty 和筛选无结果。
- Running、Success、Failed、Interrupted。
- Partial 与 Degraded。
- 403、404 和后端不可用。
- LLM Explanation 失败与重试。

### 10.6 导出

用户可导出脱敏后的诊断 JSON，包含版本、Run 概要、Metrics、Attribution、Timeline 和完整度。

## 11. 双数据源与 Replay

前端通过统一 `DiagnosticsSource` 合同读取数据：

- `RemoteDiagnosticsSource`：访问 Gateway API 和真实 RunEventStore。
- `ReplayDiagnosticsSource`：读取版本化的静态 JSON Fixture。

两种数据源使用同一套 TypeScript 类型和 React 组件。GitHub Pages 不实现另一套演示 UI。

Replay 必须包含：

1. 正常成功 Run。
2. Tool Error。
3. Subagent Timeout。
4. Guardrail Denied。
5. Checkpoint Rollback。
6. MCP Auth Error。
7. Memory Injection Error。

每个 Fixture 包含 RunRecord 摘要、原始事件或稳定诊断快照，并由 Pydantic 和 Zod 双向校验合同。

## 12. API 设计

### 12.1 AgentOps Run 列表

```text
GET /api/agentops/runs
```

按当前用户返回跨 Thread 的近期 Run，支持 `cursor`、`limit`、`status`、`started_after` 和 `started_before`。

为支持该接口，RunStore 的内存与数据库实现都需增加按 `user_id` 查询最近 Run 的能力。接口不在列表阶段对每个 Run 完整加载 Timeline，避免 N+1 查询。

### 12.2 Timeline

```text
GET /api/threads/{thread_id}/runs/{run_id}/timeline
```

参数：`phase`、`after_seq`、`limit`。

返回：`items`、`has_more`、`next_after_seq`、`data_completeness`、`warnings`。

### 12.3 Diagnostics

```text
GET /api/threads/{thread_id}/runs/{run_id}/diagnostics
```

返回 Run 状态、Metrics、Attribution、Completeness 和 Warnings。保留已有响应字段，新字段以向后兼容方式增加。

### 12.4 Export

```text
GET /api/threads/{thread_id}/runs/{run_id}/diagnostics/export
```

下载脱敏后的诊断 JSON。

### 12.5 Explanation

```text
POST /api/threads/{thread_id}/runs/{run_id}/explanation
```

请求包含 `locale`，响应包含 `status`、`summary`、`model`、`generated_at`。该接口需要独立超时、并发限制和缓存。

所有真实 Run 接口复用 `require_permission` 和 Owner 校验。

## 13. 异常恢复和降级

| 异常 | 后端行为 | 前端行为 |
| --- | --- | --- |
| EventStore 不可用 | 使用 RunRecord 返回部分 Metrics，标记 `degraded` | 保留可用指标，说明 Timeline 缺失 |
| 未知事件 | 保留 `unknown` 事件并返回 Warning | 显示 Unknown 标识 |
| Metadata 损坏 | 使用安全默认值并标记 `malformed` | 显示数据异常提示 |
| 事件超限 | 返回 `partial`、`has_more` 和游标 | 显示数据不完整 |
| LLM 超时 | 保留规则诊断，Explanation 单独失败 | 允许重试解释 |
| Running Run 长时间无事件 | 返回 `stale=true`，不擅自改成失败 | 显示“可能停滞” |
| 无权限 | 返回 403，不返回 Run 详情 | 显示权限错误 |
| Run 不存在 | 返回 404 | 显示专用空状态 |

## 14. 性能边界

- Timeline 默认每页 200 条，单页最大 2,000 条。
- 单次完整诊断最多读取 5,000 条事件，超限时标记 `partial`。
- 确定性诊断缓存键为 `run_id + latest_seq + schema_version`。
- Running Run 最快每两秒轮询，终态 Run 停止轮询。
- 性能验收目标是本地 2,000 事件的 Diagnostics P95 小于 500ms。只有实测通过后才能将数字写入 README。

## 15. GitHub Pages 与前端构建

现有 Next.js 应用包含动态路由和 Gateway rewrites，不将整个应用强制切换为静态导出。

采用共享组件、独立静态入口：

- Next.js `/agentops` 使用共享 AgentOps React 组件和 Remote/Replay 数据源。
- Vite Static Entry 使用同一套组件和 Replay 数据源，仅用于 GitHub Pages。
- AgentOps 组件不直接依赖 Next.js Router，页面外壳负责注入数据源和导航适配器。

## 16. 测试策略

### 16.1 后端单元测试

- Timeline 映射、排序、父子链路、未知事件和损坏数据。
- Metrics 权威数据源、Span 去重、Task/Subagent 去重和截断状态。
- 多故障归因优先级、伴随异常、成功 Run 中的已恢复错误。
- Tool、Subagent、MCP、Memory 和 Rollback 埋点。
- Redaction 嵌套字段、长度限制与常见凭证。
- LLM Explainer 超时、缓存和 Prompt Injection 输入。

### 16.2 API 与合同测试

- AgentOps Run 列表的用户隔离、Cursor 和状态筛选。
- Timeline 分页、Phase 筛选和 `partial`。
- Diagnostics、Export 和 Explanation 的 200/403/404/降级响应。
- Replay JSON 同时通过 Pydantic 与 Zod 校验。

### 16.3 集成与故障注入

- RunJournal -> Memory/JSONL/DB EventStore -> Diagnostics 完整链路。
- 真实 Runtime 的 Tool Error、Subagent Timeout、Guardrail、Rollback、MCP Auth Error 和 Memory Error。
- EventStore 不可用、事件损坏和 LLM 超时。

### 16.4 前端与 E2E

- Run 搜索、筛选、状态切换。
- Timeline Phase 筛选和事件详情抽屉。
- Root Cause、Partial、Degraded、Empty 和 Error 状态。
- JSON 导出。
- 桌面与移动视口的 Playwright E2E 和截图验证。
- Next.js 完整应用与 Vite Pages Demo 构建。

### 16.5 非功能验证

- 2,000 与 5,000 事件的诊断性能。
- Docker 启动 Smoke Test。
- 密钥、凭证和隐私数据扫描。

## 17. CI/CD

GitHub Actions 顺序：

1. Backend Ruff、FlowLens 单测和 Runtime 相邻回归。
2. Frontend ESLint、TypeScript、Vitest 和 Next.js Build。
3. Replay Contract 校验。
4. Vite Pages Demo Build。
5. Playwright E2E。
6. 所有检查通过后部署 GitHub Pages。

## 18. 本地启动命令

完整栈：

```bash
docker compose -f docker/docker-compose.yaml up -d --build
```

无 Key Replay：

```bash
make flowlens-demo
```

FlowLens 聚焦验证：

```bash
make flowlens-check
```

`flowlens-check` 需要执行后端聚焦测试和 Lint、前端类型与单测、Replay 合同校验和静态 Demo 构建。

## 19. README 和开源文档

根 README 使用英文，顶部链接中文 README。README 首屏必须包含：

- FlowLens AgentOps 名称与一句话定位。
- 真实 AgentOps Dashboard 截图或短 GIF。
- GitHub Pages 在线 Demo。
- 一键启动命令。
- Timeline、Metrics、Attribution、MCP 和 Memory 能力摘要。
- 架构图、诊断 JSON 示例和真实测试数字。
- DeerFlow 与 FlowLens 成果归属表。
- MIT License 和上游致谢。

文档交付：

- `README.md`：英文主文档。
- `README_zh.md`：中文完整文档。
- `docs/architecture.md`：架构与数据流。
- `docs/event-schema.md`：事件合同。
- `docs/failure-attribution.md`：归因优先级和证据。
- `docs/demo-guide.md`：Replay 与 Connected Mode 演示流程。
- `CONTRIBUTING.md`：开发、测试和事件扩展规范。
- `CHANGELOG.md`：版本发布记录。

## 20. 开源发布验收标准

FlowLens AgentOps 只有同时满足以下条件才能发布 `v0.1.0`：

- 所有对外名称统一为 FlowLens AgentOps，不再混用 RunLens。
- Tool、Subagent、MCP、Memory 和 Rollback 均有真实 Runtime 诊断证据。
- Timeline、Metrics、Attribution、Redaction、Export 和 Explainer 达到设计合同。
- Memory、JSONL 和数据库 EventStore 至少通过合同与集成验证。
- Replay Demo 在无 API Key 情况下可用。
- Docker 完整栈能启动并访问 `/agentops`。
- GitHub Pages 可交互并通过静态 E2E。
- Backend、Frontend、Contract、Build 和 E2E CI 全部通过。
- README 能清晰区分上游能力与 FlowLens 新增工作。
- 仓库不包含密钥、Token、用户 Memory 和本地临时数据。
- README 中的截图、测试数和性能数字均来自实际验证。
- 当前分支的功能变更已提交，发布工作区干净。

## 21. 实施阶段建议

实施计划应拆分为顺序依赖明确的阶段：

1. 整理当前 FlowLens MVP，统一名称与稳定诊断 Schema。
2. 补齐 Tool、Subagent、Rollback 通用 Runtime 埋点。
3. 实现 MCP 与 Memory 专项埋点、Metrics 和 Attribution。
4. 实现 Redaction、分页、完整度、Export 与 Explainer。
5. 补齐 AgentOps Run 索引与跨 Thread 查询。
6. 实现 AgentOps Dashboard 和双数据源。
7. 实现 Replay Fixtures、Vite 静态入口与 GitHub Pages。
8. 完成 Docker、CI、E2E、性能验证与安全扫描。
9. 重写双语 README，生成真实截图，完成 `v0.1.0` 发布审计。

## 22. 风险与控制

- **上游代码量掩盖个人成果**：根 README 重写，使用成果归属表和具体代码入口说明。
- **埋点影响 Runtime 热路径**：只记录轻量 metadata，复用 RunJournal 批量写入，通过基准测试验证。
- **诊断事件泄露隐私**：事件生成阶段最小化数据，API 输出阶段再执行统一脱敏。
- **指标重复计数**：明确 RunRecord 权威指标和 Span 去重规则，增加交叉事件测试。
- **归因规则误判**：返回 Evidence、Confidence 和伴随异常，通过 Replay Fixture 版本化迭代。
- **GitHub Pages 与 Next.js 实现分叉**：共享 React 组件和 DiagnosticsSource 合同，不复制业务 UI。
- **范围过大**：按实施阶段逐步交付，首版不扩展到 MCP/Memory 管理平台或生产告警。
