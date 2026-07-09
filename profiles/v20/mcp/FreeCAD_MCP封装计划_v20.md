---
title: FreeCAD MCP 封装计划 v20
created: 2026-05-10
updated: 2026-05-10
tags:
  - MCP
  - FreeCAD
  - 规划
---

# FreeCAD MCP 封装计划 v20

当前不建议直接做 MCP 主链路，原因是：

- 这套结果最稳的部分是文件结构和脚本，而不是在线服务。
- v20 的稳定点还在继续微调。
- 先把复用包跑顺，再做 MCP，维护成本更低。

## 如果后面要封 MCP

建议只封这几个动作：

- `build_workshop`
- `validate_workshop`
- `open_preview`
- `compare_versions`
- `archive_outputs`

## MCP 边界

- MCP 只做文件和外部系统操作。
- 业务判断继续留给主 agent 和 spec。

