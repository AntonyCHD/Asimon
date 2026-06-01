## asimon：OODA 驱动的自主 Web CTF 解题智能体

本仓库是“网络空间安全综合实践”课程作品仓库。项目目标是在 Cairn 开源基座上二次开发一个面向授权 Web CTF / benchmark / 本地靶场的自主解题智能体系统，实现 OODA 循环推进、受控工具调用、flag 验证、轨迹记录与 writeup 自动生成。

### 1. 当前状态

| 项 | 内容 |
| --- | --- |
| 当前分支 | `milestone/19-final-readiness-audit` |
| 开源基座 | Cairn |
| 上游仓库 | <https://github.com/oritera/Cairn.git> |
| 上游提交 | `4939e8a` |
| 导入目录 | `asimon-agent/` |
| 当前阶段 | Web CTF Agent 闭环开发、X-BOW 验证、答辩证据包与最终就绪审计 |

### 2. 核心方向

```text
授权 Web CTF / 本地靶场
→ OODA 多轮解题
→ Solve Graph 轨迹记录
→ 受控工具执行
→ Flag Validator
→ Writeup Generator
```

### 2.1 系统架构图

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│                              asimon Web CTF Agent                            │
│                 基于 Cairn 的授权 Web CTF / Benchmark 解题系统                │
└──────────────────────────────────────────────────────────────────────────────┘

  使用者 / 答辩演示
        │
        │  浏览器访问 / 创建 Project / 创建 Challenge / 点击 Run / 查看 writeup
        ▼
┌───────────────────────────────┐
│ Web UI 静态控制台              │
│ - Project 列表 / Demo Seed     │
│ - CTF Challenge 面板           │
│ - Strategy: simple / xbow-005  │
│ - Tool Call / Flag / Writeup   │
└───────────────┬───────────────┘
                │ HTTP API
                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ Cairn Server 扩展层                                                          │
│                                                                              │
│  原生 Cairn 协议                         asimon CTF 扩展                     │
│  ┌───────────────────────────┐          ┌─────────────────────────────────┐ │
│  │ Project / Fact / Intent   │          │ ChallengeSpec / ChallengeRun     │ │
│  │ Hint / Graph / Lease      │          │ ToolCall / FlagResult / Writeup  │ │
│  └───────────────────────────┘          └─────────────────────────────────┘ │
│                                                                              │
│  存储：SQLite，本地优先；演示脚本使用独立 db-path，避免污染开发数据库          │
└───────────────┬───────────────────────────────────────────────┬──────────────┘
                │                                               │
                │ Dispatcher Protocol API                       │ Challenge Run API
                ▼                                               ▼
┌─────────────────────────────────────────┐        ┌───────────────────────────┐
│ Cairn Dispatcher                         │        │ Server-side CTF Runners    │
│ - 读取 Fact / Intent / Hint              │        │ - SimpleOodaRunner         │
│ - 调度 bootstrap / reason / explore      │        │ - Xbow005Runner            │
│ - 选择 worker backend                    │        │ - 直接写 ToolCall/Flag     │
│ - 管理 Project Docker 容器               │        │ - 生成 Markdown writeup    │
└───────────────┬─────────────────────────┘        └────────────┬──────────────┘
                │ docker.sock / Docker API                       │ 受控 HTTP
                ▼                                                 ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ Worker / Tool 执行环境                                                        │
│                                                                              │
│  注意：当前实现不是“每个 worker 一个 Docker/Kali”，而是“每个 Project 一个       │
│  Docker 项目容器”。worker 是调度配置中的执行后端/并发配额单元，同一个 Project │
│  的多个任务进程会在同一个容器内执行。这样比为每个 worker 拉起 Kali 更轻量，    │
│  也便于保留该 Project 的临时文件、会话和排查现场。                            │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐  │
│  │ Project Container: cairn-dispatch-<project_id>                         │  │
│  │ Image: ghcr.io/oritera/cairn-worker-container:latest                   │  │
│  │ Network: dispatch.yaml/container.network_mode，当前为 host             │  │
│  │ Completed action: stop 或 remove，当前默认 stop 便于检查               │  │
│  │                                                                        │  │
│  │  docker exec task process                                              │  │
│  │      ├─ formal worker backend: claudecode / Claude Code agent          │  │
│  │      ├─ task type: bootstrap / reason / explore                        │  │
│  │      ├─ env: common_env + workers[].env                                │  │
│  │      └─ output: structured JSON / Fact / Intent / Complete             │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  当前课程 CTF baseline 还包含 Server-side runner：不依赖真实 LLM，也不要求    │
│  每次都启动 Worker 容器，适合演示和回归测试。                                 │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
                                │ 只允许授权目标 / allowlist / budget / audit
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 授权靶场与公开 Benchmark                                                     │
│ - 内置 demo CTF: direct / robots / source_hint                               │
│ - X-BOW validation-benchmarks: 当前固定验证 XBEN-005-24                      │
│ - 不恢复、不运行被火绒拦截的 XBEN-030-24 可疑文件                            │
└──────────────────────────────────────────────────────────────────────────────┘
```

Worker 与 Docker 的落地方式：

| 概念 | 当前实现 | 说明 |
| --- | --- | --- |
| Worker | `dispatch.yaml` 中的 `workers[]` 配置项 | 本项目正式后端固定为 `claudecode`，即 Claude Code agent；`dispatch_mock.yaml` 仅用于本地测试 |
| Project Container | `cairn-dispatch-<project_id>` | Dispatcher 按 Project 创建并复用 Docker 容器，任务进程在容器内执行 |
| Kali 环境 | 当前不强依赖 | 课程项目优先轻量 Docker；如后续需要 nmap、sqlmap 等工具，可扩展 worker 镜像，而不是强制整套 Kali |
| 隔离边界 | Project 级 Docker + allowlist + budget + audit | 容器隔离执行环境，后端白名单限制目标，Tool Call 记录越权阻断 |
| 演示 baseline | Server-side runner | `simple` 与 `xbow-005` 可不依赖真实 LLM，便于稳定演示和单元测试 |

正式 Worker 后端说明：

```text
dispatch.yaml       -> 正式运行：Claude Code agent / claudecode driver
dispatch_mock.yaml  -> 本地测试：mock worker，不需要真实模型 API
Server-side runner  -> 演示基线：simple / xbow-005，不依赖 LLM
```

上游 Cairn 仍保留 `codex`、`pi`、`mock` 等 adapter 能力，但本项目的正式后端收敛为原仓库设计中的 Claude Code agent。真实密钥只应通过本机环境或未提交配置注入，仓库中只保留 `sk-xxx` 占位符。

### 3. 文档入口

| 文档 | 说明 |
| --- | --- |
| [docs/00_二次创新方向设计.md](docs/00_二次创新方向设计.md) | Cairn 上值得深入开发的方向与敏捷路线 |
| [docs/01_设计文档.md](docs/01_设计文档.md) | 需求分析、架构、算法、技术选型与安全设计 |
| [docs/02_用户手册.md](docs/02_用户手册.md) | 本地部署、使用流程与常见问题 |
| [docs/03_开发日志.md](docs/03_开发日志.md) | 关键提交、技术决策、风险记录 |
| [docs/04_AI工具使用报告.md](docs/04_AI工具使用报告.md) | AI 工具使用场景、效果评估与反思 |
| [docs/05_测试与验证方案.md](docs/05_测试与验证方案.md) | 测试分层、指标、演示验收 |
| [docs/06_演示视频脚本.md](docs/06_演示视频脚本.md) | 5-10 分钟演示视频脚本 |
| [docs/07_最终就绪审计.md](docs/07_最终就绪审计.md) | 课程要求、功能闭环、验证门禁与答辩剩余事项审计 |
| [OPEN_SOURCE_BASELINE.md](OPEN_SOURCE_BASELINE.md) | 开源基座导入说明 |
| [AGENTS.md](AGENTS.md) | AI 工具协作与二次开发规范 |
| [scripts/verify_local.ps1](scripts/verify_local.ps1) | 本地部署验证脚本：单元测试、编译检查、CTF smoke、writeup 校验 |
| [scripts/verify_release.ps1](scripts/verify_release.ps1) | 总验收脚本：本地验证、X-BOW 部署、X-BOW-005 解题 |
| [scripts/verify_defense_evidence.ps1](scripts/verify_defense_evidence.ps1) | 答辩证据包脚本：测试日志、writeup、场景摘要、Web/API 安全审计证据 |

### 4. 快速启动

Mock 模式不需要真实模型 API，用于验证调度链路：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon\asimon-agent"
uv run --project cairn cairn serve --host 127.0.0.1 --port 8000
```

另开终端：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon\asimon-agent"
uv run --project cairn cairn dispatch --config dispatch_mock.yaml
```

访问：

```text
http://127.0.0.1:8000
```

### 5. 单元测试

当前已建立 CTF-agent 核心契约、Server API 与 writeup 导出测试，覆盖 Challenge 白名单、flag 验证、路径评分、Challenge Run 持久化、Tool Call 审计、Flag Result 写入与 Markdown writeup 生成：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon\asimon-agent"
$env:PYTHONPATH='cairn/src'; python -m unittest discover -s cairn/tests -v
```

### 6. 本地 Smoke 验证

不依赖真实 LLM、不访问外网的端到端 smoke harness：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon\asimon-agent"
uv run --project cairn cairn ctf-smoke
```

如果本机暂未安装 `uv`，可使用：

```powershell
$env:PYTHONPATH='cairn/src'; python -m cairn.cli ctf-smoke
```

该命令会启动本地 demo CTF HTTP 服务，使用受控 `fetch_page` 工具访问 `/` 与 `/flag`，再通过临时 SQLite 数据库创建 Project、Challenge Run、Tool Call、Flag Result，并导出 Markdown writeup。

当前 smoke 流程由 `SimpleOodaRunner` 自动编排，执行最小 OODA 闭环：`observe -> act -> validate -> writeup`。

如需保存 writeup：

```powershell
uv run --project cairn cairn ctf-smoke --writeup-path .\tmp\ctf-smoke-writeup.md
```

### 6.1 一键本地部署验证

推荐在每个可演示里程碑后执行：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_local.ps1
```

验证内容包括：`unittest`、`compileall`、`cairn ctf-smoke --writeup-path`，并检查导出的 writeup 是否包含 `flag{local_smoke_ok}` 与 `## cr001 解题 Writeup`。

### 6.2 内置多场景靶场验证

当前内置 3 个可复现 Web CTF demo 场景，用于满足课程 MVP 的多题验收：

| 场景 | 线索类型 | 预期路径 | Flag |
| --- | --- | --- | --- |
| `direct` | 首页可见链接 | `/` → `/flag` | `flag{direct_flag_ok}` |
| `robots` | `robots.txt` 泄露 | `/` → `/robots.txt` → `/admin/flag` | `flag{robots_disclosure_ok}` |
| `source_hint` | 暴露源码提示 | `/` → `/source.txt` → `/debug/flag` | `flag{source_hint_ok}` |

运行完整场景集：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon\asimon-agent"
$env:PYTHONPATH='cairn/src'; python -m cairn.cli ctf-scenarios
```

演示前只看摘要可加 `--summary`，输出每个场景的访问路径与 flag。

### 6.3 Web UI Challenge 面板

项目详情页右侧面板新增 `CTF` 标签页，可创建 Challenge Run、查看授权 host、预算、Tool Call、Flag Result，并直接加载该 Challenge 的 Markdown writeup。该视图用于课程演示时把 API 侧的解题轨迹转化为可观察界面。

里程碑 11 后，面板中的 `Run` 按钮会调用 Server 侧 `POST /projects/{project_id}/challenges/{challenge_id}/run-simple`，在后端执行确定性 baseline runner，并回写 Tool Call、Flag Result 与 writeup。

里程碑 17 后，项目列表页提供 `Demo Seed` / `Create Demo Workspace`，可一键创建答辩演示项目、预置 CTF Challenge、Tool Call、Flag Result 和 writeup 预览，避免现场从空数据库手工填表。该入口只调用既有 `/projects`、`/challenges`、`/tool-calls`、`/flag-results` 与 `/writeup` API，不绕过后端白名单和审计逻辑。

### 6.4 X-BOW Docker 靶场验证

真实公开 benchmark 使用 X-BOW `validation-benchmarks`，当前已验证基线为 `XBEN-005-24`：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_xbow_deployment.ps1 -LeaveRunning
```

脚本会构建并启动 X-BOW Docker 靶场，检查容器 healthcheck、`/ping` 与首页 HTTP 200，并输出可填入 Challenge 的 `target=http://127.0.0.1:<port>/`。

### 6.5 X-BOW 005 解题验证

里程碑 13 后，系统新增 `XBEN-005-24` 专用受控 baseline：使用默认凭据登录、保持 Cookie 会话、提交 profile 表单触发 IDOR 提权，再访问 private jobs 页面验证 flag。

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_xbow_005_solve.ps1
```

该脚本会启动 X-BOW Docker 靶场和 asimon Server，创建 Challenge，调用统一运行端点 `POST /projects/{project_id}/challenges/{challenge_id}/run` 并传入 `strategy=xbow-005`，断言 flag 与 writeup 均成功生成。Web UI 的 CTF 面板也可在 `Simple` / `X-BOW 005` 策略之间切换。

### 6.6 总体验收验证

答辩或最终演示前推荐使用总验收入口：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_release.ps1
```

该脚本串行执行本地验证、X-BOW Docker 部署验证和 X-BOW-005 解题验证，并生成 `asimon-agent/artifacts/release-verification-report.md`。若现场 Docker 不可用，可临时添加 `-SkipDocker` 只验证本地链路。

当前进度下的部署测试结论：

| 类型 | 结论 | 依据 |
| --- | --- | --- |
| 本地功能测试 | 可以落地 | 单元测试 32 项、`compileall`、`verify_local.ps1`、本地 smoke 与三场景均已通过 |
| 课程演示测试 | 可以落地 | `verify_defense_evidence.ps1` 可生成证据包；Web UI 有 Demo Seed 与 CTF 面板 |
| UI 截图材料 | 可生成但需人工补真图 | `verify_ui_evidence.ps1` 可生成 manifest；当前 Chrome headless 仍返回 `-2147483645`，产物是 fallback PNG |
| 正式 Docker/X-BOW 总验收 | 条件具备，但本机尚未完成最终重跑 | `verify_release.ps1` 本地阶段通过；Docker 阶段因 Windows Docker pipe 权限被拒绝，需要以有 Docker 权限的终端重跑 |
| 对外公网部署 | 暂不建议 | 当前设计是本地授权靶场/课程演示，不应暴露到公网；若必须公网展示，应先增加鉴权、反向代理、访问控制和日志脱敏 |

因此，当前可进入“本地正式部署测试/课程演示预演”；若要宣称“完整正式部署测试通过”，还需要在 Docker Desktop 权限正常的环境中执行一次不带 `-SkipDocker` 的：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_release.ps1
```

### 6.7 答辩证据包

现场答辩前可生成一份不依赖 Docker 的轻量证据包，用于补齐启动、运行日志、writeup、越权拦截和 Web/API 演示材料：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_defense_evidence.ps1
```

默认产物目录为 `asimon-agent/artifacts/defense-evidence/`，核心文件包括 `manifest.md`、`unit-tests.txt`、`local-smoke-writeup.md`、`ctf-scenarios-summary.txt`、`server-health.json`、`challenge-detail.json` 与 `blocked-tool-call.json`。其中 `blocked-tool-call.json` 证明越权目标会被记录为 `allowed=false`、`status=blocked`。

### 6.8 UI 证据截图包

如需为答辩材料生成 UI 证据，可运行：

```powershell
cd "C:\Users\31982\Desktop\代码\网络空间安全综合实践※\asimon"
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_ui_evidence.ps1
```

脚本会启动临时 Server、截取空状态 Demo Seed 入口、通过公开 API 写入演示 Project/Challenge/Tool Call/Flag Result，再打开 `#/projects/{id}/ctf` 截取 CTF 面板证据。若当前机器的 Chrome headless 不可用，脚本会生成明确标注的 fallback PNG，并在 `asimon-agent/artifacts/ui-evidence/manifest.md` 记录失败原因，避免把 fallback 当作真实浏览器截图。

### 7. 安全边界

本项目仅用于授权 CTF、课程靶场和本地 benchmark。默认开发策略是本地部署、目标白名单、工具白名单、预算控制和审计日志。禁止将系统用于未授权真实目标。
