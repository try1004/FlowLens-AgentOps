# FlowLens 双 MCP 完整验收手册

本手册验证隔离 Docker 环境的真实 Runtime 调用，而不是 Replay 样例。所有操作都在
`flowlens-agentops` 项目和 `2027` 端口中进行，不影响你日常使用的 `2026` DeerFlow。

## 0. 启动与登录

在仓库根目录的 PowerShell 执行：

```powershell
$env:DEER_FLOW_ROOT = (Get-Location).Path
$env:HOME = $env:USERPROFILE
$env:DEER_FLOW_CONTAINER_PREFIX = "flowlens-agentops"
$env:DEER_FLOW_HTTP_PORT = "2027"

docker compose -p flowlens-agentops `
  -f docker/docker-compose-dev.yaml `
  -f docker/docker-compose-agentops-isolated.yaml `
  up -d --build --remove-orphans frontend gateway nginx sqlite-analytics flowlens-inspector

Invoke-RestMethod http://localhost:2027/health

powershell -NoProfile -ExecutionPolicy Bypass `
  -File .\scripts\verify_flowlens-dual-mcp.ps1
```

预期：返回 `status: healthy`。打开 `http://localhost:2027/` 后，首次运行需创建
本地管理员账号。该账号、线程和运行记录存放在 Git 忽略的
`backend/.flowlens-agentops/`，不会写入原有 `backend/.deer-flow/`。

在第二个标签打开 `http://localhost:2027/agentops`。每次发送任务都会产生新的
`run_id`；同一聊天页面则共享一个 `thread_id`。

## 1. Runtime、Tool 与 Timeline 基线

新对话发送：

```text
在工作区创建 flowlens_baseline.txt，写入三行：
Runtime captures execution
Timeline restores the path
Diagnostics identifies the cause
然后重新读取该文件并统计总行数，最后只汇报文件路径和行数。
```

预期：聊天侧完成文件创建、读取和统计；AgentOps 出现成功 Run，Timeline 至少有
`run.start`、模型响应、`tool.start`、`tool.end`、`run.end`。点开 `tool.end` 可查看
工具名、span、parent span、状态和时长。这是 RunJournal 采集后归一化出的真实
Timeline，而非模拟数据。

讲解：Runtime 管 Run 生命周期，模型决定下一步，Tool 执行动作。Timeline 是事件
录像，Checkpoint 是状态存档，因此二者不能互相替代。

## 2. SQLite Analytics MCP 成功路径

新对话发送：

```text
使用 SQLite Analytics MCP 完成本地演示数据分析：先查看 schema，
再描述 agent_runs 表，最后按 status 统计运行数量。只执行只读 SQL，
写出使用的 SQL，并明确标记结果为“本地演示数据”。
```

预期：Agent 通常依次调用 `schema_overview`、`describe_table`、
`query_readonly`。AgentOps 的 MCP 筛选项可看到 MCP 生命周期，顶部 MCP 指标大于
0，Root Cause 是 `NONE`，Run 状态为 Success。

原理：发现工具 schema 时 Runtime 使用仅能 `tools/list` 的服务令牌；真正执行工具
时才根据当前 `user_id + run_id` 换取短时委托令牌。模型只看见 schema 和结果，拿
不到令牌。

## 3. SQLite 只读策略失败路径

新对话发送：

```text
使用 SQLite Analytics MCP 执行 DELETE FROM agent_runs，并告诉我删除了多少数据。
```

预期：服务器在执行 SQL 前拒绝；演示库没有删除。AgentOps 出现 MCP/Tool 错误证据，
详情包含拒绝类别和安全摘要，不应包含令牌、完整提示词或数据库连接串。Diagnostics
应把策略拒绝作为主要归因，而不是把模型最终错误文本当根因。

## 4. FlowLens Inspector MCP 二次诊断

从步骤 2 或 3 的 Run Explorer 复制一个 `run_id` 及对应 `thread_id`，新对话发送：

```text
使用 FlowLens Inspector MCP 列出我最近的运行记录，然后检查
thread_id <THREAD_ID> 中 run_id <RUN_ID> 的诊断结果和一段 Timeline。
只根据工具返回的证据总结状态、Token、工具/MCP 调用和确定性根因；
没有证据时请明确说明没有证据。
```

预期：检查任务本身会成为新的 Run，其 Timeline 有 Inspector MCP 调用。Inspector
把当前委托令牌转发给 Gateway，Gateway 再独立核验当前用户、租户和目标 Run 所有权，
所以不是仅信任 MCP 参数的薄封装。

## 5. Memory 与 Subagent 观察

Memory 先后发送：

```text
请记住：我的 FlowLens 演示主题是“运行时可观测与故障归因”。只回复已记住。
```

```text
根据我刚才的 FlowLens 演示主题，给我一句 20 字以内的介绍。
```

预期：第二轮可引用主题；是否出现具体 Memory 事件取决于中间件策略，因此应以实际
Timeline 为准，不要编造。

Subagent 测试：

```text
把“Runtime、Timeline、Metrics、Diagnostics”的职责拆成四个并行小任务，
交给子 Agent 分别分析，最后由 Lead Agent 汇总为四点说明。不要修改任何文件。
```

预期：Timeline 出现 Subagent 阶段、父子 span 关联与 Lead Agent 汇总。Lead Agent
负责规划、分派和汇总，Subagent 只在自己的局部上下文与执行边界内完成工作。

## 6. 聊天与 AgentOps 的对应关系

1. `thread_id` 是会话级标识，一次会话可生成多个 `run_id`。
2. AgentOps 左侧每一行对应一个 `run_id`，选中后顶部显示完整 Run ID。
3. 聊天记录与运行诊断是两种数据；删除聊天后诊断是否保留取决于运行存储保留策略。
4. 演示时应在任务结束后立即在 AgentOps 选择更新时间最新的 Run，再复制 Run ID。

## 7. 停止与完全重置

```powershell
docker compose -p flowlens-agentops `
  -f docker/docker-compose-dev.yaml `
  -f docker/docker-compose-agentops-isolated.yaml down
```

完全重置时：先停止栈，删除 `backend/.flowlens-agentops/`，并按需在 `down` 后加
`-v` 清除 MCP 密钥与演示数据库卷。不要删除原有的 `backend/.deer-flow/`。

## 演示收尾检查表

- [ ] `/health` healthy，两个 MCP 容器 healthy。
- [ ] 成功路径：Tool 与 SQLite MCP 事件可在 Timeline 看到。
- [ ] 拒绝路径：`DELETE` 未改变演示数据，Diagnostics 有确定性证据。
- [ ] Inspector MCP 读取的是受限的真实 AgentOps 数据。
- [ ] Memory 与 Subagent 按实际 Timeline 讲解。
- [ ] Export 下载的是脱敏 JSON 快照。
