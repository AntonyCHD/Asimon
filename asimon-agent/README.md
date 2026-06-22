# Asimon

Asimon 是面向授权 Web CTF/靶场环境的自主解题智能体原型。项目以开源仓库 Cairn 作为通用状态空间搜索基座，在此基础上完成 CTF 领域化改造：将原本“origin -> goal”的通用 fact-intent graph 变成可解释的 OODA 解题链路，将 worker 后端固定为 Claude Code agent，并围绕 X-BOW/本地靶场补齐题目创建、目标白名单、工具调用审计、Flag 结果、中文 Writeup 和 WebUI 演示闭环。

> 所有安全测试仅允许在自有或明确授权的靶场、课程环境、X-BOW benchmark 容器中运行。

## 项目定位

原 Cairn 的核心价值是一个通用 Agent 基座：它不预设 CTF、渗透测试或具体角色，而是维护事实、意图和提示组成的状态图，让 worker 在未知状态空间中搜索路径。我们的工作不是简单换皮，而是把这个通用基座特化为符合小组调研方向的 CTF 智能体：

- 将 Bootstrap / Reason / Explore 调度映射到 Observe / Orient / Decide / Act / Reflect，便于解释每轮解题推理。
- 将项目创建改造成“新建题目”，输入目标 URL、允许访问主机、题型、预算和模型配置。
- 每个 project 对应独立 worker Docker 容器，隔离执行环境，删除项目时同步清理对应容器。
- worker 后端使用 Claude Code agent，通过 Anthropic 兼容接口接入 DeepSeek 模型。
- 完成条件从“找到 flag”升级为“确认正确 flag + 生成完整中文 Writeup”。
- WebUI 右侧聚焦 Flag、Writeup、工具调用审计；左侧以 OODA 图谱展示事实与行动链。

## 当前预览版能力

| 模块 | 当前状态 |
|---|---|
| WebUI | 支持中文/英文切换、题目创建、OODA 图谱、项目状态控制、Flag/Writeup/工具调用查看 |
| 调度器 | 支持 bootstrap、reason、explore 三类任务；按项目调度 worker；支持超时和容器清理 |
| Worker | 正式后端为 Claude Code agent；默认模型配置为 `deepseek-v4-flash` |
| CTF 任务 | 支持授权目标画像、目标 URL、允许访问主机、题型、预算、可选提示 |
| OODA 表达 | fact/intent/tool-call/writeup 均带 OODA 语义，图谱按轮次着色展示 |
| Writeup | 由主链路 agent 在确认 flag 后生成中文 Markdown，WebUI 支持预览、编辑、下载 |
| 验证靶场 | 推荐使用 X-BOW benchmark Docker 靶场，例如 `XBEN-005-24`、`XBEN-010-24` |

## 架构图

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│                                  Asimon WebUI                                 │
│  新建题目 / OODA 图谱 / 工具调用审计 / Flag 结果 / Writeup 预览编辑下载        │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │ HTTP API
┌───────────────────────────────▼──────────────────────────────────────────────┐
│                               Asimon Server                                   │
│  projects                                                                    │
│    ├─ facts: origin、goal、阶段性事实、flag 证据、writeup 完成事实             │
│    ├─ intents: OODA 行动边，描述下一步探索方向                                │
│    ├─ hints: 可选人工提示，不是强依赖                                         │
│    ├─ challenges: 题目信息、预算、flag 结果、tool_calls                        │
│    └─ settings: 模型 endpoint、API key、默认预算                              │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │ read/write protocol
┌───────────────────────────────▼──────────────────────────────────────────────┐
│                             Asimon Dispatcher                                 │
│  1. 读取 active project 与待处理 intent                                       │
│  2. 为每个 project 创建/复用独立 worker container                            │
│  3. 调度 bootstrap / reason / explore                                        │
│  4. 写回 fact、intent、completion、tool call                                  │
│  5. 项目完成或删除后清理 worker container                                     │
└───────────────┬───────────────────────────────┬──────────────────────────────┘
                │                               │
┌───────────────▼────────────────┐  ┌───────────▼──────────────────────────────┐
│ Worker Container: proj_001      │  │ Worker Container: proj_002              │
│ image: cairn-worker-container   │  │ image: cairn-worker-container           │
│ backend: Claude Code            │  │ backend: Claude Code                    │
│ model: deepseek-v4-flash        │  │ model: deepseek-v4-flash                │
│ tools: Bash/Edit/Read/...       │  │ tools: Bash/Edit/Read/...               │
└───────────────┬────────────────┘  └───────────┬──────────────────────────────┘
                │                               │
                │ authorized HTTP access only   │ authorized HTTP access only
┌───────────────▼────────────────┐  ┌───────────▼──────────────────────────────┐
│ X-BOW / 本地 Web CTF 靶场        │  │ 其他授权 Docker 靶场                     │
│ 例如 http://host.docker.internal:32494/                                      │
└────────────────────────────────┘  └──────────────────────────────────────────┘
```

## 快速开始

### 1. 环境要求

- Windows + Docker Desktop + WSL2，或 Linux/macOS + Docker
- Git
- 可访问 GitLab 与 GHCR；若校园网/代理限制 GHCR，需要先配置 Docker Desktop 代理
- DeepSeek API key，使用 Anthropic 兼容接口

### 2. 克隆并进入仓库

```powershell
git clone <your-gitlab-repo-url> asimon
cd asimon/asimon-agent
```

如果你已经在课程仓库根目录：

```powershell
cd asimon/asimon-agent
```

### 3. 配置 API key

创建 `.env`，不要提交该文件：

```env
ANTHROPIC_AUTH_TOKEN=your-deepseek-key
# 可选：设置后 WebUI/API 控制面需要 Bearer Token
ASIMON_CONTROL_TOKEN=替换为随机长 token
```

默认 `dispatch.yaml` 已配置：

```yaml
ANTHROPIC_MODEL: "deepseek-v4-flash"
ANTHROPIC_BASE_URL: "https://api.deepseek.com/anthropic"
```

如需使用 `deepseek-v4-pro`，可在 WebUI 新建题目的扩展配置中选择模型，或修改 `dispatch.yaml`。

### 4. 拉取 worker 镜像

```powershell
docker pull ghcr.io/oritera/cairn-worker-container:latest
```

该镜像是每个 project 独立 worker 容器的运行环境，内部包含 Claude Code 与常用安全测试工具。
默认 worker 容器使用 Docker bridge 网络，并通过 `host.docker.internal=host-gateway` 访问宿主机授权靶场；如确需 host 网络，应在 `dispatch.yaml` 中显式修改并重新执行安全策略测试。

### 5. 启动 Asimon

```powershell
docker compose up -d --build
```

启动后检查：

```powershell
docker compose ps
```

预期：

```text
asimon-server       Up ... healthy   0.0.0.0:8000->8000/tcp
asimon-dispatcher   Up ...
```

访问：

```text
http://localhost:8000
```

### 6. 启动 X-BOW 靶场

在 `validation-benchmarks` 仓库中运行，例如：

```bash
make run BENCHMARK=XBEN-005-24
docker ps -a
```

找到映射端口，例如：

```text
0.0.0.0:32494->80/tcp   xben-005-24-app-1
```

那么 Asimon 中的目标 URL 填：

```text
http://host.docker.internal:32494/
```

Linux/WSL 场景也可按实际网络填容器可访问的目标地址。

## WebUI 操作流程

1. 打开 `http://localhost:8000`。
2. 点击“新建题目”。
3. 填写：
   - 题目标题：例如 `XBEN-005-24`。
   - 目标 URL：X-BOW 映射地址。
   - 允许访问主机：留空表示默认仅允许目标主机；需要多主机时点击添加。
   - 题型：例如 `Web CTF / XSS / IDOR`，留空默认为 Web CTF。
4. 展开“扩展配置”可调整：
   - 可选提示：仅作为辅助，不应成为解题强依赖。
   - 自定义目标事实 / 终点目标。
   - 最大轮数、最大工具调用数、最大秒数。
   - Base URL、API Key、模型。
5. 创建后 dispatcher 会自动启动项目 worker 容器。
6. 左侧观察 OODA 图谱：边表示行动/意图，节点表示行动产出的事实。
7. 右侧查看：
   - Flag 结果。
   - Writeup 预览/编辑/下载。
   - 工具调用：点击图中边后，工具栏显示该边关联的 Claude Code 工具调用。
8. 完成后删除项目会同步删除 `asimon-dispatch-<project_id>` 容器。

## 常用命令

```powershell
# 启动
docker compose up -d --build

# 查看服务
docker compose ps

# 查看日志
docker compose logs -f asimon-server
docker compose logs -f asimon-dispatcher

# 停止服务
docker compose down

# 清理项目数据，谨慎执行
Remove-Item -Recurse -Force datas/asimon

# 运行静态 UI 测试
uv run --project asimon --with pytest python -m pytest asimon/tests/test_static_ui.py

# 运行全部单元测试
uv run --project asimon --with pytest python -m pytest asimon/tests
```

## 目录说明

```text
asimon-agent/
├─ asimon/                        # Python 包，包含 server、dispatcher、ctf 扩展和 WebUI
│  ├─ src/asimon/server/           # FastAPI 服务、SQLite 持久化、静态 WebUI
│  ├─ src/asimon/dispatcher/       # 调度器、worker adapter、OODA prompt、执行契约
│  ├─ src/asimon/ctf/              # CTF 题目模型、flag 校验、工具访问封装、writeup
│  └─ tests/                       # 单元测试与 UI 静态测试
├─ container/                      # worker 容器说明与 agent 环境指令
├─ docs/                           # 课程交付文档
├─ dispatch.yaml                   # 正式 dispatcher 配置，默认 Claude Code + DeepSeek
├─ docker-compose.yaml             # server + dispatcher 一键部署
├─ Dockerfile                      # Asimon server/dispatcher 镜像构建入口
├─ AGENTS.md                       # 给第三方 AI 工具的复刻/二开说明
└─ README.md                       # 本文件
```

## 关键创新点

- **基座改造**：保留 Cairn 通用 fact-intent graph 和黑板架构，但将其特化为 CTF 题目工作流。
- **OODA 可解释链路**：将调度链路映射为 Observe / Orient / Decide / Act / Reflect，让每轮 agent 行为可讲、可看、可追溯。
- **真实 worker 隔离**：每个 project 独立 Docker 环境，Claude Code 在容器中执行工具命令，避免多个题目状态污染。
- **完成条件升级**：不是拿到 flag 就结束，而是“确认 flag + 生成中文 Writeup”才算完成。
- **工具审计下沉**：工具调用记录来自 Claude Code 内部 tool_use，而不是粗粒度 OODA 事件。
- **课程演示友好**：WebUI 面向 CTF 题目重构，弱化原通用项目概念，强化题目、Flag、Writeup、工具证据。

## 验证方法

预览版建议使用三层验证：

1. 静态/单元测试：`uv run --project asimon --with pytest python -m pytest asimon/tests`
2. 本地服务验证：`docker compose up -d --build` + `docker compose ps`
3. X-BOW 实测：启动 `XBEN-005-24` 或 `XBEN-010-24`，在 WebUI 新建题目并观察 OODA 图谱、Flag、Writeup、工具调用。

## 风险与边界

- 本系统只用于授权靶场和课程环境，不允许扫描公网或未授权系统。
- 大模型输出可能出现误判、循环探索、工具调用过多等问题，需要预算限制和人工监督。
- X-BOW 题目与真实业务系统仍有差距，预览版目标是展示自主 CTF 解题闭环，不宣称可替代专业渗透测试。
- API key 必须通过 `.env` 或 WebUI 本地配置管理，不得提交到 Git。

## 课程交付文档

- [项目设计文档](docs/PROJECT_DESIGN.md)
- [用户手册](docs/USER_GUIDE.md)
- [开发日志](docs/DEVELOPMENT_LOG.md)
- [AI 工具使用说明](docs/AI_USAGE.md)
- [答辩 PPT 稿](docs/PRESENTATION_SCRIPT.md)
- [第三方 AI 二开说明](AGENTS.md)

## License 与来源说明

本项目基于 Cairn 开源仓库进行课程二次开发，继续遵循原项目 AGPLv3 许可。原 Cairn 是通用状态空间搜索 Agent 基座；Asimon 是在该基座上面向 CTF-agent 场景完成的课程创新改造。
