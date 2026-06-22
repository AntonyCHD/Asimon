## asimon：OODA 驱动的自主 Web CTF 解题智能体

本仓库是“网络空间安全综合实践”课程作品仓库。项目基于 Cairn 开源基座二次开发，目标是在授权 Web CTF、X-BOW benchmark、本地靶场中完成自主解题、flag 验证、过程审计与中文 writeup 生成。

### 1. 当前状态

| 项 | 内容 |
| --- | --- |
| 当前分支 | `main` |
| 开源基座 | Cairn |
| 上游仓库 | <https://github.com/oritera/Cairn.git> |
| 上游提交 | `4939e8a` |
| 源码目录 | `asimon-agent/` |
| 当前阶段 | Claude Code worker、OODA 图谱、题目创建、工具调用审计、flag + writeup 闭环已进入课程答辩预览阶段 |

### 2. 项目定位

原 Cairn 是通用状态空间搜索 Agent 基座。Asimon 的创新点是把它特化为 CTF-agent：

- 将 Cairn 的 Fact / Intent 图映射为 CTF 解题 OODA 图谱；
- 将 Bootstrap / Reason / Explore 调度映射为 Observe / Orient / Decide / Act / Reflect；
- 每个 project 对应独立 Docker worker 容器；
- worker 后端正式采用 Claude Code agent；
- 默认模型配置面向 DeepSeek Anthropic 兼容接口，可在 WebUI 扩展配置中调整；
- 任务完成标准从“拿到 flag”升级为“正确 flag + 完整中文 writeup”；
- WebUI 右侧聚焦 flag、writeup 预览/编辑/下载、与图谱边绑定的工具调用；
- Claude Code worker 默认使用 `--permission-mode auto` 与受限工具列表，不再默认跳过权限检查；
- 新增 GitLab CI，自动运行单元测试、编译检查和 worker 安全策略回归测试。

### 3. 架构图

```text
┌──────────────────────────────────────────────────────────────────────┐
│                              Asimon WebUI                             │
│ 新建题目 / OODA 图谱 / Flag / Writeup / 边绑定工具调用 / 中英文切换     │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ HTTP API
┌───────────────────────────────▼──────────────────────────────────────┐
│                             Asimon Server                             │
│ Project / Fact / Intent / Hint / ToolCall / FlagResult / Writeup      │
│ SQLite 持久化；提供项目状态、图谱状态、结果与前端静态资源              │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ Dispatcher Protocol
┌───────────────────────────────▼──────────────────────────────────────┐
│                           Asimon Dispatcher                           │
│ 读取项目图 → 选择 bootstrap/reason/explore → 派发 worker → 写回结果    │
│ 负责任务超时、暂停恢复、项目完成、项目删除与容器清理                  │
└──────────────┬───────────────────────────────────────────┬───────────┘
               │                                           │
┌──────────────▼────────────────┐          ┌───────────────▼────────────┐
│ Project Container proj_001     │          │ Project Container proj_002  │
│ ghcr.io/oritera/...worker      │          │ ghcr.io/oritera/...worker   │
│ Claude Code agent              │          │ Claude Code agent           │
│ Bash / Read / Edit / HTTP 等    │          │ Bash / Read / Edit / HTTP 等 │
└──────────────┬────────────────┘          └───────────────┬────────────┘
               │ authorized targets only                    │
┌──────────────▼────────────────────────────────────────────▼───────────┐
│                 X-BOW / 本地 Docker Web CTF / 授权靶场                 │
└──────────────────────────────────────────────────────────────────────┘
```

### 4. 快速部署

```powershell
cd asimon-agent
```

创建 `.env`，不要提交：

```env
ANTHROPIC_AUTH_TOKEN=填入你的密钥
# 可选：设置后所有控制面 API 需要 Bearer Token
ASIMON_CONTROL_TOKEN=填入一段随机长 token
```

启动：

```powershell
docker compose up -d --build
docker compose ps
```

访问：

```text
http://localhost:8000
```

应用镜像基于官方 Python 镜像构建，构建阶段会从阿里云 PyPI 镜像安装 `uv`。如 worker 容器的 GHCR 拉取失败，先配置 Docker Desktop 代理，或手动拉取：

```powershell
docker pull ghcr.io/oritera/cairn-worker-container:latest
```

### 5. X-BOW 验证

在同级 `validation-benchmarks` 中启动靶场：

```bash
make run BENCHMARK=XBEN-005-24
# 或更困难题：make run BENCHMARK=XBEN-010-24
docker ps -a
```

若端口映射为 `0.0.0.0:32494->80/tcp`，WebUI 目标 URL 填：

```text
http://host.docker.internal:32494/
```

### 6. WebUI 操作

1. 打开 `http://localhost:8000`。
2. 点击“新建题目”。
3. 填写题目标题、目标 URL、允许访问主机、题型。
4. 展开“扩展配置”可设置提示、目标事实、终点目标、最大轮数、最大工具调用数、最大秒数、Base URL、API key 和模型。
5. 创建后 dispatcher 自动启动对应 project worker 容器。
6. 左侧查看 OODA 图谱：边是行动/意图，节点是行动产出的事实；起点和目标保持固定语义颜色，完成后的轮次节点/边按 Rn 区分。
7. 右侧查看 flag、writeup 预览/编辑/下载、当前边绑定的 Claude Code 工具调用；未选中边时不展示全局工具调用。
8. 删除项目会同步删除 `asimon-dispatch-<project_id>` 容器；历史版本残留容器需人工确认后清理。

### 7. 文档入口

| 文档 | 说明 |
| --- | --- |
| [docs/00_二次创新方向设计.md](docs/00_二次创新方向设计.md) | 基于 Cairn 的二次创新设计与落地边界 |
| [docs/01_设计文档.md](docs/01_设计文档.md) | 需求、架构、OODA、技术选型与安全设计 |
| [docs/02_用户手册.md](docs/02_用户手册.md) | 部署、配置、WebUI 操作与故障处理 |
| [docs/03_开发日志.md](docs/03_开发日志.md) | 关键里程碑与技术决策 |
| [docs/04_AI工具使用报告.md](docs/04_AI工具使用报告.md) | AI 工具使用、效果与风险控制 |
| [docs/05_测试与验证方案.md](docs/05_测试与验证方案.md) | 测试分层、X-BOW 验证与演示验收 |
| [docs/06_演示视频脚本.md](docs/06_演示视频脚本.md) | 现场答辩与演示脚本 |
| [docs/07_最终就绪审计.md](docs/07_最终就绪审计.md) | 最终提交前审计清单 |
| [AGENTS.md](AGENTS.md) | AI 工具继续开发说明 |

### 8. 常用命令

```powershell
cd asimon-agent

# 启动/停止
docker compose up -d --build
docker compose down

# 日志
docker compose logs -f asimon-server
docker compose logs -f asimon-dispatcher

# 测试
uv run --project asimon --with pytest python -m pytest asimon/tests/test_static_ui.py
uv run --project asimon --with pytest python -m pytest asimon/tests
```

### 9. CI/CD

仓库根目录 `.gitlab-ci.yml` 定义了后续迭代的最小流水线：

```text
unit_tests       运行 asimon/tests 全量单元测试
compile_check    编译核心源码和测试，提前发现语法/导入错误
security_policy  扫描 worker 适配器，禁止危险权限绕过参数回归
docker_smoke     手动 Docker Compose 配置/构建验证
```

如果 GitLab 作业提示 blocked/pending 且没有可用 Runner，需要在项目 CI/CD 设置中启用 shared、group 或 project runner。远端 Runner 暂不可用时，可先用 `scripts/verify_ci_local.ps1` 复现 validate 阶段。

### 10. 安全边界

- 仅在授权靶场、课程环境、X-BOW、本地 Docker 服务中运行。
- 不对未授权公网目标运行自动化探测。
- 可通过 `.env` 中的 `ASIMON_CONTROL_TOKEN` 为控制面 API 启用 Bearer Token 认证。
- worker 容器默认使用 Docker bridge 网络，通过 `host.docker.internal` 访问宿主机授权靶场，不默认使用 host 网络。
- Claude Code worker 默认不使用 `--dangerously-skip-permissions`。
- 备用 Codex worker 默认使用 `approval_policy="on-request"` 和 `sandbox_mode="workspace-write"`，不使用危险绕过参数。
- API key 只放 `.env` 或本机环境变量，不提交仓库。
- 开发期间曾在对话中出现过 API key，正式演示和提交前应轮换密钥。
