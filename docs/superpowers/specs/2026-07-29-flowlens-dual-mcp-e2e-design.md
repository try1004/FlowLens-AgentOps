# FlowLens 双 MCP 端到端验证设计

> 日期：2026-07-29
>
> 状态：已确认设计，待实施计划审核
>
> 适用分支：`codex/runlens-agentops`

## 1. 目标与边界

本设计将 FlowLens AgentOps 从运行记录查看器完善为可真实执行、可复现、可解释的 DeerFlow Agent 工程。最终本地 Docker 环境中应同时具备：

1. Agent 通过 SQLite Analytics MCP 查询受控演示数据库。
2. Agent 通过 FlowLens Inspector MCP 查询历史 Run、Timeline、Metrics 和确定性 Diagnostics。
3. `sqlite-analytics` Skill 为模型提供稳定的分析方法、只读约束和输出格式。
4. 两类 MCP 调用都被写入 RunJournal，并由 AgentOps 派生为 Timeline、Metrics 与 Diagnostics。
5. 用户可以在隔离工作树中重启 DeerFlow，按测试脚本演示成功、拒绝和故障归因路径。

本次不实现 MCP 写操作、完整 Prompt/Memory/附件读取、外部身份平台控制台、生产吞吐量结论或未经实测的业务效果。

## 2. 总体架构

```mermaid
flowchart LR
    U["用户任务"] --> R["DeerFlow Runtime"]
    R --> S["sqlite-analytics Skill"]
    R --> C["MCP Client"]
    C --> A["SQLite Analytics MCP"]
    A --> DB[("本地 SQLite 演示数据")]
    C --> I["FlowLens Inspector MCP"]
    I --> G["Gateway AgentOps 只读 API"]
    G --> RS[("Run / Event Store")]
    DB --> T["ToolMessage 回注"]
    I --> T
    T --> R
    R --> J["RunJournal / RunEventStore"]
    J --> TL["Timeline"]
    TL --> M["Metrics"]
    TL --> D["Diagnostics"]
    D --> UI["AgentOps 工作台"]
```

运行链路为：用户输入创建 `thread_id` 下的 `run_id`；Runtime 加载可用 Skill 与 MCP 工具；Lead Agent 决策并触发 MCP 调用；MCP 结果以 ToolMessage 回注；循环结束后 RunJournal 事件持久化并派生出可视化诊断数据。

## 3. SQLite Analytics MCP

SQLite Analytics MCP 是 Agent 的真实业务数据工具，使用 Streamable HTTP，仅暴露 Docker 内部网络。

### 3.1 工具契约

- `schema_overview`：返回允许访问的数据表和简短用途。
- `describe_table`：返回单个允许数据表的字段、类型和示例语义，不返回数据库连接信息。
- `query_readonly`：执行受限只读查询，返回有上限的结构化行、列名、执行耗时和截断标记。

数据库由可读的 `seed.sql` 在本地环境生成，并在界面、测试和文档中明确标记为演示数据。它不替代真实业务数据库，也不用于虚构线上结论。

### 3.2 安全约束

- 只允许 `SELECT`、`WITH ... SELECT` 与 `EXPLAIN QUERY PLAN`。
- 同时通过 SQL 语法预检和 SQLite Authorizer 限制写入、DDL、附加数据库、危险 PRAGMA 与扩展加载。
- 限制结果行数、响应体大小和单次查询时间。
- 运行时身份仅从受限委托 Token 获取；模型不能指定或覆盖用户、租户和 Scope。
- Token、数据库 URL、Authorization Header 和敏感配置不会进入模型消息、Timeline、Checkpoint、导出文件或普通日志。

## 4. FlowLens Inspector MCP

FlowLens Inspector MCP 是 Agent 的运行诊断工具，使用 Streamable HTTP，通过 Gateway 的只读 API 获取数据，绝不直接读取 Run 数据库。

### 4.1 工具契约

- `health_check`：返回 MCP、Gateway 和数据源的健康状态与受控延迟信息。
- `list_runs`：列出当前授权主体可访问的 Run，支持线程、状态和游标分页。
- `get_run_diagnostics`：返回确定性根因、证据引用、建议动作与核心指标。
- `get_timeline_window`：返回指定 Run 的脱敏 Timeline 窗口，包含事件序号、Span 关系、状态和耗时。
- `compare_runs`：对比两条已授权 Run 的耗时、Token、工具、MCP、Subagent、Memory、错误和根因差异。

### 4.2 鉴权与数据边界

复用现有短期委托 Token、`tenant_id`、`user_id` 与 Scope 基础设施。MCP Server 校验 Token 与工具 Scope；Gateway 再次校验 Token、租户、用户和目标 Run 所有权。无权或不存在资源统一返回不泄露存在性的响应语义。

所有 Inspector 工具都是只读的，且不调用 LLM 做归因。MCP Server 另写脱敏的 append-only 审计记录；业务 Timeline 只保留 MCP 生命周期和必要的错误分类。

## 5. sqlite-analytics Skill

新增 `skills/public/sqlite-analytics/`，由以下内容组成：

- `SKILL.md`：触发条件、分析顺序、只读原则、何时停止和回答格式。
- `references/query-policy.md`：允许的查询类型、最小化查询策略、行数上限、敏感字段规则与拒绝话术。
- `references/report-template.md`：结论、证据、SQL 摘要和局限性四段式报告模板。
- `evals/`：触发、非触发、只读拒绝、工具异常与输出格式评估集。

Skill 不是工具，也不执行数据库操作；它向模型提供按需加载的方法规范。SQLite Analytics MCP 才暴露实际远程能力，模型仍根据当前任务决定是否调用工具。

## 6. 可观测性与前端

RunJournal 记录 MCP 连接、工具发现、调用开始、调用结果、鉴权失败、SQL 拒绝、超时和服务错误等脱敏事件。RunEventStore 保持 append-only 原始事件；Timeline 是其归一化视图；Metrics 从运行管理器和 Timeline 派生；Diagnostics 使用确定性优先级规则归因。

前端继续使用已实现的 FlowLens Apple 风格调查工作台：中性背景、统一 token、有限强调色、Trace Waterfall、Timeline 筛选、事件详情、Metrics 和 Root Cause。Remote 模式必须读取 Docker 中 Gateway 的真实 Run，不使用 Replay fixture 伪装真实结果。没有原始耗时的 Trace 条以 `~` 标示估算时长。

## 7. 本地隔离部署

所有验证以 `codex/runlens-agentops` 工作树作为 Docker 挂载源，不修改主目录 `main` 的未提交文件。

部署步骤为：记录旧容器状态和日志；停止占用 2026 端口的旧 DeerFlow 开发容器；以独立 Compose 项目启动 `frontend`、`gateway`、`nginx`、SQLite Analytics MCP、FlowLens Inspector MCP 与数据库初始化任务；健康检查通过后访问 `http://localhost:2026/` 和 `http://localhost:2026/agentops`。

两个 MCP 服务不映射公共宿主机端口，只允许 Gateway 所在 Docker 网络访问。验收成功前不合并到主目录 `main`。

## 8. 验收矩阵

1. 容器、Gateway、两个 MCP 服务和数据库初始化均健康。
2. DeerFlow MCP Client 完成工具发现，工具元数据正确进入可用工具集合。
3. Agent 使用 SQLite MCP 查询表结构与只读统计，返回结构化结果。
4. `sqlite-analytics` Skill 被正确触发，并遵循查询策略和报告模板。
5. Remote AgentOps 页面能按真实 `run_id` 显示 Runtime、Model、MCP、Tool 与终态事件。
6. 危险 SQL 请求被 MCP 拒绝，Timeline 有证据，Diagnostics 给出确定性根因与建议动作。
7. Agent 通过 Inspector MCP 查询上一条 Run 的诊断和 Timeline，并给出基于证据的复盘。
8. 缺 Scope、无效 Token、服务不可达和超时均有受控失败语义，且不会泄露凭据或越权数据。
9. 含 Memory 与 Subagent 的两条真实对话可在 AgentOps Timeline 中观察到对应阶段事件。
10. 诊断导出 JSON 可保留 `thread_id`、`run_id`、`span_id`、Timeline、Metrics 和 Diagnostics 的可解释关系。

## 9. 实施阶段

1. SQLite Analytics MCP、演示数据库、只读防线与契约测试。
2. FlowLens Inspector MCP 五工具、委托鉴权、Gateway 契约和审计测试。
3. Skill、Runtime MCP 事件、Metrics/Diagnostics 规则与前端真实数据展示。
4. Docker 隔离部署、真实 Agent 端到端测试、响应式截图、逐模块教学手册。

每个阶段执行：失败测试、最小实现、聚焦回归、格式与类型检查、独立提交。所有项目价值陈述以新鲜命令输出和本地端到端证据为准。
