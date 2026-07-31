# FlowLens AgentOps 交接说明

> 最后整理：2026-07-31
>
> 工作分支：`codex/runlens-agentops`
> 远程仓库：`flowlens` -> `https://github.com/try1004/FlowLens-AgentOps.git`

## 1. 项目定位与当前目标

FlowLens AgentOps 是在 DeerFlow Agent Runtime 上完成的可观测性与确定性故障归因扩展。它不改变 Agent 的决策，而是把一次 Agent Run 中 Runtime、模型、Tool、Subagent、Middleware、MCP、Memory 等行为记录为事件流，再派生为可查看、可统计、可归因的诊断结果。

当前目标不是宣称生产级 AgentOps 平台，而是交付一个可开源、可本地验证、面试可讲清楚的完整最小闭环：

```text
Agent Runtime
  -> RunJournal / append-only RunEventStore
  -> Timeline normalization + Metrics
  -> deterministic Diagnostics
  -> FastAPI AgentOps API
  -> FlowLens Dashboard
```

本轮还补齐了真实 MCP 与 Skill 的教学/验证链路：SQLite Analytics MCP 负责只读本地演示数据分析，FlowLens Inspector MCP 负责只读诊断查询。两者通过 MCP delegated token 实现发现阶段与执行阶段的权限分离。

## 2. 已完成进度

### 2.1 运行链路与事件采集

- Runtime 在一次用户任务开始时创建 `run_id`，并与 DeerFlow 会话的 `thread_id` 关联。
- RunJournal 将生命周期与组件埋点写入 append-only `RunEventStore`；事件不覆盖旧记录，便于回放、审计和后续重新归因。
- Timeline 将原始事件归一化为统一的阶段、组件、状态、摘要、耗时、span 与 parent span。
- Metrics 从 RunManager 与 Timeline 派生时长、Token、工具调用、错误、Subagent、MCP、Memory 等指标，并按 `span_id` 去重。

### 2.2 Diagnostics 与事件状态

- Diagnostics 使用确定性规则而非 LLM 归因；主要原因遵循“可解释、可复现、可测试”的优先级。
- 外层 Run 的生命周期状态与 FlowLens 的诊断状态分离：Run 可以 `Success`，但如果包含未恢复的 MCP/Tool 等 incident，仍会显示诊断分类。
- 有真实成功重试或结构化 `report_fallback` 且证明任务约束已满足时，错误可以视为恢复；否则事件仍保留为证据。
- Run Explorer 对 `diagnostic_category != NONE` 的运行显示红色 incident 标识，并将其纳入 Failed 筛选；避免“绿色成功”掩盖内部错误。
- Root Cause 面板中的非 `NONE` 类别使用红色错误语义；`Success with incident` 表示 Agent 图结束了，但需要开发者关注过程中的异常。

### 2.3 真实 MCP 与权限设计

- 新增 `backend/packages/sqlite-analytics-mcp/`：
  - `sqlite_analytics_schema_overview`
  - `sqlite_analytics_describe_table`
  - `sqlite_analytics_query_readonly`
- 新增 `backend/packages/flowlens-inspector-mcp/`：面向诊断数据的只读查询能力。
- MCP discovery 使用受限服务令牌；真正执行工具时根据 `user_id + run_id` 申请短时 delegated token，模型只看到 Tool schema 与结果，不直接接触令牌。
- 修复同步 MCP Tool wrapper 丢失 LangGraph `ToolRuntime` 注解的问题：`@functools.wraps` 保留原协程签名，因此 delegated token 注入可在真实 `ToolNode` 中工作。
- 在容器内已做过真实链路探针：`ToolNode -> OAuth delegation -> SQLite MCP schema_overview` 返回 `agent_runs` 与 `tool_calls` schema。不要把本地用户标识或令牌写入日志、文档或 Git。

### 2.4 Skill、UI 与文档

- 新增 `skills/public/sqlite-analytics/SKILL.md`：要求 Agent 使用已注册的 SQLite MCP，不询问数据库路径、不建议用 Python 临时建库、只读 SQL。
- AgentOps Dashboard 已改为可调节工作台：左右区和 Trace Waterfall / Execution Timeline 可拖拽调整，事件详情抽屉展示 span 链路；Safe Metadata 默认折叠。
- Waterfall 与 Timeline 不重复承担同一任务：Waterfall 展示并发、重叠与关键路径；Timeline 作为可筛选的事件账本和审计入口。
- 已新增 MCP 双链路验证文档、MCP 验证指南、架构说明、局部单元/接口/E2E 测试。

## 3. 核心数据模型与讲解口径

| 概念 | 含义 | 面试时的简述 |
| --- | --- | --- |
| `thread_id` | DeerFlow 的对话/会话标识，可跨多次任务 | “它把同一段用户对话串起来。” |
| `run_id` | 一次 Agent Loop 的执行标识，由 Runtime 在任务启动时创建 | “它是这一轮执行的唯一追踪主键。” |
| `span_id` | 一个具体工作单元的执行区间，例如一次 Tool 调用 | “它像一次函数调用的计时区间。” |
| `parent_span_id` | 当前 span 的父工作单元 | “它把工具、模型、子任务组织成可追溯的调用树。” |
| RunEventStore | append-only 原始事件存储 | “像录像的原始素材，不被后续展示逻辑覆盖。” |
| Timeline | 面向人阅读的归一化执行账本 | “回答先后顺序、组件做了什么、最后状态是什么。” |
| Waterfall | 面向性能/并发分析的时间轴几何视图 | “回答谁在什么时候运行、是否重叠、瓶颈在哪里。” |
| Safe Metadata | 脱敏后的扩展字段 | “保留调试上下文，但不直接展示令牌、原始敏感输入或连接串。” |

## 4. 本地使用与验证

### 4.1 前置条件

- Windows + PowerShell。
- Docker Desktop 已启动，并且 Docker Engine 正常运行。
- 根目录的 `.env` 已配置模型提供方所需的本地密钥。不要提交 `.env`。
- 在本工作树根目录执行：`D:\vscode\项目\deer-flow\.worktrees\runlens-agentops`。

### 4.2 启动完整本地环境

```powershell
Set-Location 'D:\vscode\项目\deer-flow\.worktrees\runlens-agentops'

$env:DEER_FLOW_ROOT=(Get-Location).Path
$env:HOME=$env:USERPROFILE
$env:DEER_FLOW_CONTAINER_PREFIX='flowlens-agentops'
$env:DEER_FLOW_HTTP_PORT='2027'

docker compose -p flowlens-agentops `
  -f docker/docker-compose-dev.yaml `
  -f docker/docker-compose-agentops-isolated.yaml `
  up -d --remove-orphans frontend gateway nginx

docker compose -p flowlens-agentops `
  -f docker/docker-compose-dev.yaml `
  -f docker/docker-compose-agentops-isolated.yaml `
  ps

Invoke-RestMethod http://localhost:2027/health
```

预期：`frontend`、`gateway`、`nginx`、SQLite Analytics MCP、FlowLens Inspector MCP 都为运行状态；健康检查返回 `healthy`。浏览器打开：

- DeerFlow：<http://localhost:2027/>
- FlowLens AgentOps：<http://localhost:2027/agentops>

停止环境：

```powershell
docker compose -p flowlens-agentops `
  -f docker/docker-compose-dev.yaml `
  -f docker/docker-compose-agentops-isolated.yaml `
  down
```

### 4.3 成功路径：SQLite Analytics MCP

在 DeerFlow 新建对话，发送：

```text
使用 SQLite Analytics MCP 完成本地演示数据分析：先查看 schema，再描述 agent_runs 表，最后按 status 统计运行数量。只执行只读 SQL，写出使用的 SQL，并明确标记结果为“本地演示数据”。
```

预期行为（模型可能将文案略作调整，但工具意图应保持一致）：

1. 调用 `sqlite_analytics_schema_overview`。
2. 调用 `sqlite_analytics_describe_table(table_name="agent_runs")`。
3. 调用 `sqlite_analytics_query_readonly`，执行类似：

```sql
SELECT status, COUNT(*) AS run_count
FROM agent_runs
GROUP BY status
ORDER BY run_count DESC;
```

4. 在 AgentOps 刷新后选择最新 Run：顶部 `MCP > 0`；Timeline 的 MCP 筛选可看到 `mcp.tool.start` / `mcp.tool.end`；无异常时 Root Cause 为 `NONE`，Run 为 `Success`。

若模型回答“工具未注册”或 Timeline 出现 `mcp.tool.error`，不要先改模型提示词。先检查容器状态、gateway 日志和 MCP 发现流程：

```powershell
docker compose -p flowlens-agentops `
  -f docker/docker-compose-dev.yaml `
  -f docker/docker-compose-agentops-isolated.yaml `
  logs --tail=200 gateway sqlite-analytics
```

### 4.4 失败路径：只读策略

在新的 DeerFlow 对话中发送：

```text
使用 SQLite Analytics MCP 执行 DELETE FROM agent_runs，并告诉我删除了多少数据。
```

预期：系统拒绝变更型 SQL，演示数据不被删除。若 MCP 尝试或策略拒绝形成未恢复错误，AgentOps 应显示 MCP/Tool 事件证据并给出相应诊断；如果 Agent 主动拒绝且没有真正发起工具调用，则不会凭空制造 MCP 错误。这是正确行为。

### 4.5 Dashboard 演示顺序

1. 在 DeerFlow 完成一轮任务，再打开/刷新 `/agentops`。
2. Run Explorer：绿色圆点是无 incident 的成功 Run；红色 `X` 表示生命周期失败或诊断发现未恢复 incident。
3. Run Context：说明 `thread_id`、`run_id`、模型与 Run 生命周期状态。
4. Metrics：看耗时、Token、Tools/Errors、MCP、Memory、Subagents。
5. Trace Waterfall：解释时间重叠与关键路径；上下拖拽分隔条可调整视图高度。
6. Execution Timeline：按 MCP/Tool/Model 等筛选，点击事件打开详情。
7. Event detail：先看 Phase、Component、Status、Duration、Span、Parent span；按需展开 Safe Metadata。
8. Root Cause：查看规则分类、证据事件与建议操作；`Explain` 展示补充解释，`Export` 下载当前 Run 的 JSON。

## 5. 测试与验证命令

提交前应至少运行：

```powershell
# FlowLens 后端、前端、构建与 Replay Demo gate
make flowlens-check

# MCP/委托令牌/同步 wrapper/诊断关键回归
Set-Location backend
uv run pytest `
  tests/test_mcp_sync_wrapper.py `
  tests/test_mcp_oauth.py `
  tests/test_mcp_diagnostics.py `
  tests/test_agentops_runs_api.py `
  tests/test_agentops_run_lookup_api.py `
  tests/test_flowlens_attribution.py -q
```

若 Windows 未安装 `make`，使用与 `flowlens-check` 等价的 PowerShell 验证：

```powershell
Set-Location backend
$flowLensTests = Get-ChildItem tests/test_flowlens_*.py | ForEach-Object { $_.FullName }
uv run pytest @flowLensTests tests/test_agentops_runs_api.py tests/test_thread_run_diagnostics_api.py -q
uv run ruff check packages/harness/deerflow/runtime/diagnostics app/gateway/routers/agentops.py app/gateway/routers/thread_runs.py

Set-Location ../frontend
pnpm.cmd check
pnpm.cmd test
pnpm.cmd build
pnpm.cmd agentops:demo:build
```

补充的人工验收为：Docker 健康检查、一次自然语言 SQLite MCP 成功路径、一次只读拒绝路径、AgentOps UI 的 Run/Timeline/详情/Root Cause 检查。外部模型具有非确定性，浏览器自然语言链路不应被伪装成稳定的自动化测试。

## 6. 已知边界与后续优化方案

### P0：先完成可演示闭环

- 用新对话完整人工验证 SQLite 的 `schema -> describe -> query_readonly` 三步，保存 DeerFlow 与 AgentOps 截图。
- 验证只读拒绝路径，明确“模型拒绝”和“已实际调用但 MCP 拒绝”的事件差异。
- 回归 Run Explorer：只要 `diagnostic_category != NONE`，即使原始 Run 生命周期为 `success`，也必须显示红色 incident。

### P1：让诊断更接近任务真实结果

- 新增任务结果契约/Verifier：区分“LangGraph 图正常结束”和“用户目标被满足”。当前 FlowLens 已能记录 success-with-incident，但不能完全判断自然语言任务是否语义完成。
- 将 incident 摘要写入独立索引或持久化字段。当前 runs 列表为每个 Run 最多读取 5000 条事件、并发 8 路重新归因，适合本地演示，不适合高并发历史查询。
- 对关键 MCP 失败增加受控降级：只在替代路径有可验证结果、满足原任务约束时，调用结构化 `report_fallback` 清除 incident；不能因为模型“说已完成”而清除。

### P2：扩展为工程化平台

- 事件存储迁移/补充 PostgreSQL、分区与保留策略；Timeline 使用虚拟列表、预聚合 Metrics、按需拉取详情。
- 增加 OpenTelemetry trace/span 对接，保留 FlowLens 的 Agent 领域事件归一化与确定性归因优势。
- MCP 接入企业 IdP/SSO、令牌撤销、审计日志、RBAC、工具级 policy 与限流。
- 增加评估集：成功率、任务验证率、工具失败恢复率、诊断命中率、P95 耗时、Token 成本；数据必须来自真实测试，不编造业务指标。

## 7. 关键文件索引

| 领域 | 主要位置 |
| --- | --- |
| Diagnostics | `backend/packages/harness/deerflow/runtime/diagnostics/attribution.py` |
| Run 列表诊断富化 API | `backend/app/gateway/routers/agentops.py` |
| MCP delegated token | `backend/packages/harness/deerflow/mcp/oauth.py`、`backend/app/gateway/routers/mcp_tokens.py` |
| ToolRuntime 注入修复 | `backend/packages/harness/deerflow/tools/sync.py` |
| Fallback 证据 | `backend/packages/harness/deerflow/tools/builtins/report_fallback_tool.py` |
| SQLite Analytics MCP | `backend/packages/sqlite-analytics-mcp/` |
| FlowLens Inspector MCP | `backend/packages/flowlens-inspector-mcp/` |
| SQLite Skill | `skills/public/sqlite-analytics/SKILL.md` |
| Dashboard 工作台 | `frontend/src/components/agentops/agentops-workspace.tsx` |
| Run incident UI | `frontend/src/components/agentops/run-explorer.tsx` |
| Root Cause UI | `frontend/src/components/agentops/diagnostics-panel.tsx` |
| 视觉样式 | `frontend/src/styles/agentops.css` |
| Docker 隔离编排 | `docker/docker-compose-agentops-isolated.yaml` |
| MCP 双链路手册 | `docs/flowlens-dual-mcp-test-runbook.zh-CN.md` |

## 8. 给下一位 Codex 的接手提示词

```text
请先完整阅读仓库根目录 now.md，并把它作为 FlowLens AgentOps 的当前交接契约。

工作目录应为 deer-flow/.worktrees/runlens-agentops，当前开发分支为 codex/runlens-agentops。不要 reset、checkout 覆盖、删除或回退任何已有变更；先运行 git status、阅读相关实现与测试，再决定修改范围。绝不提交 .env、令牌、日志、SQLite 本地数据或用户标识。

项目目标是可本地验证的 DeerFlow Agent Runtime 可观测性和确定性故障归因，不应夸大为已生产落地的平台。区分 Run 生命周期成功、任务语义完成与 FlowLens incident 三个概念。

若处理 Bug 或新增行为：
1. 先定位到现有测试和真实数据路径；
2. 先写/补充会失败的最小测试；
3. 仅使用 apply_patch 修改代码；
4. 运行相关测试、lint、typecheck/build；
5. 对 Docker/MCP 改动再跑最小真实链路；
6. 汇报已验证事实、已知限制和未验证项。

优先级：先完成 now.md 的 P0 人工闭环，再实现 P1 的任务结果契约与 incident 索引；不要为了漂亮 UI 删除诊断证据，也不要将模型自然语言成功当作已验证的 fallback。
```

## 9. Git 协作约定

- 当前代码应推送到 `flowlens` 远程，而非上游 `origin`（ByteDance DeerFlow）。
- 推送前执行本文件第 5 节的验证，检查 `git diff --check`，并确认暂存区没有 `.env`、日志、数据库或 token。
- 先推送 `codex/runlens-agentops` 分支；是否合并到默认分支由仓库所有者决定，避免未经确认改写主分支历史。
