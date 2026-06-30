## 项目协作说明

### 1. 项目目标

本仓库用于课程作品“基于 OODA 循环的自主 Web CTF 解题智能体系统设计与实现”。当前 `asimon-agent/` 基于 Cairn 开源项目二次开发，正式方向是授权 Web CTF / X-BOW / 本地靶场智能解题，不得扩展为面向未授权真实目标的攻击工具。

### 2. 当前主线

- WebUI：新建题目、OODA 图谱、flag、writeup、工具调用审计。
- Server：保存 Project、Fact、Intent、ToolCall、FlagResult、Writeup。
- Dispatcher：调度 bootstrap / reason / explore，管理项目容器生命周期。
- Worker：每个 project 独立 Docker 容器，正式后端为 Claude Code agent。
- 模型：默认使用 DeepSeek Anthropic 兼容接口，可在 WebUI 扩展配置中修改。

### 3. 目录说明

```text
asimon/
├── README.md                 # 项目总览与部署入口
├── AGENTS.md                 # AI 协作与继续开发说明
├── docs/                     # 课程交付文档（含 specs/ 协议规范）
│   ├── 00_选题调研报告.md
│   ├── 01_设计文档.md
│   ├── 02_用户手册.md
│   ├── 03_开发日志.md
│   ├── 04_AI工具使用报告.md
│   ├── 05_威胁建模与安全分析.md
│   ├── 06_TLS部署指南.md
│   ├── 07_安全扫描报告.md
│   └── specs/                # dispatcher 与 server 协议设计文档
└── asimon-agent/             # Asimon 源码，基于 Cairn 二次开发
```

### 4. 开发原则

- 小步提交，每个提交只做一个明确变更。
- 不提交真实 API key、Git token、Cookie、SSH 私钥或靶场外部凭据。
- 默认只测试本地、课程靶场、X-BOW 或明确授权目标。
- 优先维护 OODA 语义、项目容器隔离、工具调用审计、中文 writeup 完整性。
- 修改用户可见行为时，同步更新 `README.md` 和 `docs/`。
- 不得恢复 `--dangerously-skip-permissions` 或 `--dangerously-bypass-approvals-and-sandbox` 作为默认 worker 参数。
- 涉及评分项、演示流程或安全边界变化时，同步更新对应正式交付文档。

### 5. 推荐验证

```powershell
cd asimon
uv run --project asimon-agent/asimon --with pytest python -m pytest asimon-agent/asimon/tests
uv run --project asimon-agent/asimon python -m compileall -q asimon-agent/asimon/src/asimon/ctf asimon-agent/asimon/src/asimon/dispatcher asimon-agent/asimon/src/asimon/server asimon-agent/asimon/tests

cd .\asimon-agent
docker compose up -d --build
docker compose ps
```

### 6. AI 工具使用规范

- AI 可以辅助阅读源码、生成测试、整理文档和提出重构方案。
- AI 生成代码必须由开发者理解后再提交。
- 涉及安全功能时，必须检查目标白名单、预算限制和日志审计。
- 涉及外部资料时，保留来源链接或在文档中注明依据。
- 正式演示前轮换开发对话中暴露过的 API key。
