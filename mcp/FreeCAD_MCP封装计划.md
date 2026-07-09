---
title: FreeCAD MCP 封装计划
created: 2026-05-09
updated: 2026-05-09
tags:
  - MCP
  - FreeCAD
  - CAD
---

# FreeCAD MCP 封装计划

## 封装时机

先不要急着封 MCP。只有当本地脚本在 2-3 个项目里稳定复跑后，再把它封成 MCP。

当前阶段目标：

- spec 格式稳定
- FreeCAD 生成脚本稳定
- validator 能发现真实错误
- 输出文件能被客户或后续软件打开

## MCP 工具边界

建议未来封装 4 类工具：

| MCP tool | 输入 | 输出 | 说明 |
| --- | --- | --- | --- |
| `cad_extract_spec` | Word/docx、参考图、客户修改文本 | draft spec JSON | 可保留待确认字段 |
| `cad_build_freecad` | spec JSON、图纸类型 | FCStd、DXF、SVG、PNG/PDF、build report | 调用 FreeCAD headless |
| `cad_validate` | spec JSON、输出目录 | validation JSON | 做尺寸、重叠、输出文件检查 |
| `cad_package_delivery` | 输出目录、客户要求 | 交付包清单 | 只打包通过验收的文件 |

## OpenCAD 位置

OpenCAD 可以后续封成另一个可选工具：

- 生成参数化设备符号
- 维护可复用 feature tree
- 输出部件 STEP/tree
- 给 FreeCAD 主图使用

但它不直接负责当前二维工程图 sheet 的最终生成。

## 主 agent 调用方式

主 agent 只做：

- 读客户要求
- 决定图纸类型和资料优先级
- 分派 spec 提取、生成、验收
- 汇总问题和交付物

重复动作放 skill，外部系统放 MCP，可并行任务放 subagents。
