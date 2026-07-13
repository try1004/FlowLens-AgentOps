# FlowLens AgentOps

面向多 Agent Runtime 的证据驱动可观测性与确定性故障归因系统。

[![FlowLens CI](https://github.com/try1004/FlowLens-AgentOps/actions/workflows/flowlens-ci.yml/badge.svg)](https://github.com/try1004/FlowLens-AgentOps/actions/workflows/flowlens-ci.yml)
[![GitHub Pages](https://github.com/try1004/FlowLens-AgentOps/actions/workflows/flowlens-pages.yml/badge.svg)](https://github.com/try1004/FlowLens-AgentOps/actions/workflows/flowlens-pages.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

[English](./README.md) | 中文

![FlowLens AgentOps Dashboard](./docs/assets/flowlens-agentops-dashboard.png)

[Pages 演示](https://try1004.github.io/FlowLens-AgentOps/) | [快速开始](#快速开始) | [架构文档](./docs/architecture.md)

> 本项目基于 MIT License 的 [DeerFlow 2.0](https://github.com/bytedance/deer-flow) 二次开发。DeerFlow 提供 Agent Runtime、Tools、Subagents、Memory、MCP、Sandbox 和应用基础；FlowLens 新增本文所述的诊断与 AgentOps 产品层。

## 项目解决什么问题

Checkpoint 能恢复状态，却不能解释一次多 Agent 任务为什么失败；最后一条异常也无法还原中间的决策链路。FlowLens 将轻量运行事件以 append-only 方式写入 RunEventStore，并提供：

- 跨 Model、Tool、Subagent、Middleware、MCP、Memory、Runtime 的统一 Timeline；
- 基于 RunRecord 权威计数和关联 Span 去重的 Metrics；
- 带证据、伴随原因、置信度和排查建议的确定性 Attribution；
- 脱敏诊断导出，以及不能修改规则分类的可选 LLM 解释；
- 复用同一套 UI 的真实 Connected 模式与七类无 Key Replay 场景。

## 核心能力

- **Run Explorer**：跨 Thread 检索当前用户拥有的近期 Run。
- **Execution Timeline**：按阶段筛选，通过 `span_id` / `parent_span_id` 还原父子链路并查看安全 metadata。
- **Health Metrics**：展示耗时、Token、Tool、Subagent、错误、MCP、Memory、Rollback 和数据完整度。
- **Root Cause**：给出规则根因、证据事件、伴随异常、置信度与处理建议。
- **Replay 模式**：覆盖 Success、Tool Error、Subagent Timeout、Guardrail Denied、Checkpoint Rollback、MCP Auth Error、Memory Error。
- **Connected 模式**：通过带权限和 Owner 校验的 API 读取真实 Gateway 与 RunEventStore。
- **工程交付**：Next.js 路由、Vite 静态构建、Docker/Nginx Demo、CI 与 GitHub Pages。

<img src="./docs/assets/flowlens-agentops-mobile.png" width="280" alt="FlowLens AgentOps 移动端 Root Cause 视图" />

## 总体架构

```mermaid
flowchart LR
    Runtime["DeerFlow Agent Runtime"] --> Journal["RunJournal 埋点"]
    Journal --> Store["Append-only RunEventStore"]
    Store --> Redaction["递归脱敏"]
    Redaction --> Timeline["Timeline 归一化"]
    Timeline --> Metrics["Metrics 聚合"]
    Timeline --> Attribution["确定性故障归因"]
    Attribution --> Explainer["可选 LLM Explainer"]
    Timeline --> API["只读 AgentOps API"]
    Metrics --> API
    Attribution --> API
    API --> Remote["RemoteDiagnosticsSource"]
    Fixtures["合成 Replay Fixtures"] --> Replay["ReplayDiagnosticsSource"]
    Remote --> Dashboard["共享 AgentOps Dashboard"]
    Replay --> Dashboard
```

诊断链路是只读旁路，不修改 Checkpoint、Prompt、RunRecord 状态或历史事件。详细边界见 [架构文档](./docs/architecture.md)。

## 快速开始

### 使用 pnpm 启动无 Key Replay

```bash
git clone https://github.com/try1004/FlowLens-AgentOps.git
cd FlowLens-AgentOps/frontend
corepack enable
pnpm install --frozen-lockfile
pnpm agentops:demo:dev
```

访问 `http://localhost:5173`。Replay 使用合成且通过契约校验的数据，不需要后端、模型、账号或 API Key。

### 使用 Docker 启动无 Key Replay

```bash
git clone https://github.com/try1004/FlowLens-AgentOps.git
cd FlowLens-AgentOps
make flowlens-demo
```

访问 `http://localhost:4173`，使用 `make flowlens-stop` 停止。

### 连接真实 DeerFlow Runtime

```bash
make setup
make up
```

访问 `http://localhost:2026/agentops`。Connected 模式需要正常的 DeerFlow 配置、认证与至少一个模型 Provider，并与 Replay 共用 React 组件和 Zod 契约。

## 诊断 API

| 方法   | 路径                                                        | 作用                                                            |
| ------ | ----------------------------------------------------------- | --------------------------------------------------------------- |
| `GET`  | `/api/agentops/runs`                                        | 当前用户的跨 Thread 游标分页 Run 列表                           |
| `GET`  | `/api/threads/{thread_id}/runs/{run_id}/timeline`           | 按 Phase 查询 Timeline，默认 200、上限 2,000 条                 |
| `GET`  | `/api/threads/{thread_id}/runs/{run_id}/diagnostics`        | Timeline、Metrics、Attribution、Warning 与完整度，上限 5,000 条 |
| `GET`  | `/api/threads/{thread_id}/runs/{run_id}/diagnostics/export` | 下载同一份脱敏诊断契约                                          |
| `POST` | `/api/threads/{thread_id}/runs/{run_id}/explanation`        | 对确定性规则结果生成可选自然语言解释                            |

真实 Run API 复用 DeerFlow 的权限检查与 Owner 校验。

## 上游能力与 FlowLens 工作归属

| DeerFlow 基础                                            | FlowLens 新增                                                 |
| -------------------------------------------------------- | ------------------------------------------------------------- |
| LangGraph Agent Runtime 与 RunManager                    | 诊断事件规范与 RunJournal 埋点适配                            |
| Lead Agent、SubagentExecutor、Tools、Middleware、Sandbox | 带 Span 父子关系的统一 Timeline                               |
| MCP Client、Session、Tools 与 OAuth                      | MCP Session、Tool、OAuth 诊断事件                             |
| Memory Middleware、Queue、Updater                        | 不记录 Memory 原文的注入与更新诊断                            |
| Checkpoint、RunEventStore、RunRecord                     | Metrics、完整度、Warning、确定性归因与导出                    |
| Gateway 权限和认证                                       | 当前用户隔离的 AgentOps 索引与只读诊断 API                    |
| Next.js Workspace                                        | AgentOps Dashboard、双数据源、Replay Fixtures、Pages 静态入口 |

FlowLens 不把 DeerFlow Runtime 模块描述为个人原创。详见 [NOTICE](./NOTICE) 与保持不变的 [MIT License](./LICENSE)。

## 已验证证据

以下快照记录于 2026-07-13：

| 门禁                          | 实际结果                                                 |
| ----------------------------- | -------------------------------------------------------- |
| 后端 FlowLens/API 聚焦测试    | 53 条通过                                                |
| 前端 Vitest                   | 219 条通过                                               |
| Next 与静态 Replay Playwright | 5 条通过，覆盖路由、桌面、平板和手机流程                 |
| 密钥扫描                      | Git 跟踪文件中未发现高置信凭据                           |
| 进程内诊断基准                | 2,000 事件、20 次迭代，中位数 24.7578 ms，P95 36.5606 ms |

基准只测本地 Python 的 Redaction、Timeline、Metrics 和 Attribution，不包含网络、模型、数据库和浏览器耗时。复现命令：

```bash
make flowlens-benchmark
make flowlens-check
```

机器可读结果见 [flowlens-benchmark.json](./docs/assets/flowlens-benchmark.json)。

## 安全与隐私

- 在 Timeline、Export、Explainer 之前递归遮蔽 Authorization、Cookie、API Key、OAuth Token、Password、Client Secret 和 Memory 原文字段。
- Tool 内容有长度上限；Explainer 只接收脱敏结构化证据、没有 Tools，且不能修改 `primary_cause`。
- 未知事件保留为 `phase=unknown`；损坏 metadata 返回 Warning，而不是让整个诊断失败。
- 截断时返回 `data_completeness=partial`，EventStore 降级时返回 `degraded`，不会伪装成完整数据。
- `scripts/check_flowlens_secrets.py` 只扫描 Git 跟踪文本文件，Finding 永不输出命中的凭据值。

## 文档

- [架构与数据流](./docs/architecture.md)
- [事件 Schema 与埋点](./docs/event-schema.md)
- [故障归因规则](./docs/failure-attribution.md)
- [Replay 与 Connected 演示指南](./docs/demo-guide.md)
- [贡献指南](./CONTRIBUTING.md)
- [版本记录](./CHANGELOG.md)

## 当前边界

首个版本聚焦开发者诊断，不是 MCP 配置后台、Memory 原文编辑器、计费系统、生产告警平台，也不替代 OpenTelemetry、LangSmith 等分布式追踪工具。Replay 全部使用合成数据；Connected 模式仍由 DeerFlow 负责 Runtime 配置与凭据。

## License 与致谢

本仓库继续使用 [MIT License](./LICENSE) 并保留上游版权声明。FlowLens AgentOps 是基于 [ByteDance DeerFlow](https://github.com/bytedance/deer-flow) 的二次开发，感谢 DeerFlow 作者和贡献者提供 Runtime 与应用基础。
