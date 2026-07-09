---
title: v20 profile
created: 2026-05-10
updated: 2026-05-10
tags:
  - profile
  - v20
  - CAD
  - FreeCAD
---

# v20 profile

这是当前默认稳定 profile，对应一套已验证的 v20 绘图约束。

## 稳定基线

- 不画房间 hatch 斜线
- 不画厂区内部贯穿横竖线
- 只保留外侧尺寸标注
- 轴号圈靠近厂区
- 输出 `FCStd / DXF / SVG / PNG / PDF / build report / validation`

## 项目输入

目标项目需要有：

```text
02_迭代/v20/输入/workshop_layout_spec.json
02_迭代/v20/输入/reference_style_spec.json
```

可参考本 profile 的模板：

```text
profiles/v20/templates/
```

## 推荐运行

```powershell
python .\core\scripts\run_profile_from_project_root.py --project-root "<项目根目录>" --profile v20
```

## 样例

已验证样例在：

```text
examples/v20/
```
