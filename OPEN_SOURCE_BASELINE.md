## 开源基座导入说明

### 基本信息

- 上游项目：Cairn
- 上游仓库：<https://github.com/oritera/Cairn.git>
- 导入提交：`4939e8a`
- 导入分支：`feature/cairn-innovation-base`
- 导入目录：`asimon-agent/`
- 导入时间：2026-05-26

### 重命名策略

本分支将上游 `Cairn` 工程以 `asimon-agent` 目录名导入到课程作品仓库，作为“基于 OODA 循环范式的自主 Web CTF 解题智能体系统”的工程基座。评审整改阶段已完成当前运行包名迁移：Python 包从 `cairn` 改为 `asimon`，CLI 入口从 `cairn` 改为 `asimon`，Docker 服务名改为 `asimon-server` / `asimon-dispatcher`。文档仍保留 Cairn 作为上游来源说明。

当前二次创新已经在后续提交中逐步落地：

- 将课程方案中的 OODA 主控、flag 验证、中文 writeup 与 X-BOW / 本地靶场验证映射到 Asimon Server / Dispatcher / Worker 架构。
- 完成 WebUI 产品名、前端标题、favicon/logo、Python 包名、CLI 入口和 Docker 服务名的 Asimon 化。
- 新增功能通过独立提交记录区分“上游基座”和“小组创新实现”，便于答辩时说明二次开发边界。
