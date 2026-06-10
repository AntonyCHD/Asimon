## 开源基座导入说明

### 基本信息

- 上游项目：Cairn
- 上游仓库：<https://github.com/oritera/Cairn.git>
- 导入提交：`4939e8a`
- 导入分支：`feature/cairn-innovation-base`
- 导入目录：`asimon-agent/`
- 导入时间：2026-05-26

### 重命名策略

本分支将上游 `Cairn` 工程以 `asimon-agent` 目录名导入到课程作品仓库，作为“基于 OODA 循环范式的自主 Web CTF 解题智能体系统”的工程基座。当前仅完成工程目录级重命名，暂未批量重命名 Python 包 `cairn`，原因是上游代码内部存在大量稳定导入路径，过早替换包名会增加无关破坏面。

当前二次创新已经在后续提交中逐步落地：

- 将课程方案中的 OODA 主控、flag 验证、中文 writeup 与 X-BOW / 本地靶场验证映射到现有 Cairn Server / Dispatcher / Worker 架构。
- 在保持上游 Python 包名 `cairn` 稳定的前提下，完成 WebUI 产品名、前端标题、favicon/logo 和根目录文档的 Asimon 化。
- 新增功能通过独立提交记录区分“上游基座”和“小组创新实现”，便于答辩时说明二次开发边界。
