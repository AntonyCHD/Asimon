## asimon：OODA 驱动的自主 Web CTF 解题智能体

本仓库是“网络空间安全综合实践”课程作品仓库。项目目标是在 Cairn 开源基座上二次开发一个面向授权 Web CTF / benchmark / 本地靶场的自主解题智能体系统，实现 OODA 循环推进、受控工具调用、flag 验证、轨迹记录与 writeup 自动生成。

### 1. 当前状态

| 项 | 内容 |
| --- | --- |
| 当前分支 | `milestone/16-defense-evidence-pack` |
| 开源基座 | Cairn |
| 上游仓库 | <https://github.com/oritera/Cairn.git> |
| 上游提交 | `4939e8a` |
| 导入目录 | `asimon-agent/` |
| 当前阶段 | Web CTF Agent 闭环开发、X-BOW 验证与答辩证据包整理 |

### 2. 核心方向

```text
授权 Web CTF / 本地靶场
→ OODA 多轮解题
→ Solve Graph 轨迹记录
→ 受控工具执行
→ Flag Validator
→ Writeup Generator
```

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
