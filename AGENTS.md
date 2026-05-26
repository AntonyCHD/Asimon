## 项目协作说明

### 1. 项目目标

本仓库用于课程作品“基于 OODA 循环的自主 Web CTF 解题智能体系统设计与实现”。当前 `asimon-agent/` 基于 Cairn 开源项目导入，后续二次开发应围绕授权 Web CTF / benchmark / 本地靶场，不得扩展为面向未授权真实目标的攻击工具。

### 2. 目录说明

```text
asimon/
├── asimon-agent/              # Cairn 开源基座，后续核心开发目录
├── docs/                      # 课程交付文档
├── img/                       # 调研与答辩图片
├── 调研报告.md                # 小组调研报告
├── OPEN_SOURCE_BASELINE.md    # 开源基座来源说明
└── AGENTS.md                  # AI 工具协作说明
```

### 3. 开发原则

- 保持小步提交，每个提交只做一个明确变更。
- 不提交真实 API key、Git token、Cookie、SSH 私钥或靶场外部凭据。
- 默认只测试本地、课程靶场或明确授权目标。
- 优先保留 Cairn 原始可运行性，再逐步新增 OODA / CTF 语义。
- 修改调度、协议、数据库 schema 前，先更新 `docs/01_设计文档.md` 或补充迁移说明。

### 4. 推荐开发流程

```powershell
git checkout feature/cairn-innovation-base
git pull
git checkout -b feature/<short-topic>
```

完成修改后：

```powershell
git status --short
git diff --stat
git add <files>
git commit -m "<clear message>"
```

### 5. 本地验证优先级

1. `dispatch_mock.yaml` 跑通 Server / Dispatcher。
2. 单个本地 Web challenge 跑通 OODA 轨迹。
3. 增加 flag validator 和 writeup generator。
4. 再接入真实 Agent 或 benchmark 子集。

### 6. AI 工具使用规范

- AI 可以辅助阅读源码、生成测试、整理文档和提出重构方案。
- AI 生成代码必须由开发者理解后再提交。
- 涉及安全功能时，必须检查目标白名单、工具白名单和日志审计。
- 涉及外部资料时，保留来源链接或在文档中注明依据。

