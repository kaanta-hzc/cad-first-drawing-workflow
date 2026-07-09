---
title: CAD-first 工程图 SOP
created: 2026-05-10
updated: 2026-05-10
tags:
  - SOP
  - CAD
  - FreeCAD
---

# CAD-first 工程图 SOP

1. 收资料
   - Word / 参考图 / 批注 / 历史版
   - 按“最新明确修改 > Word > 参考图 > 旧版”排优先级

2. 写 canonical spec
   - 只写硬约束
   - 不确定内容写 `待确认`
   - 保留尺寸、轴网、房间、设备、标注和导出规则

3. 选 profile 出图
   - 默认用 `profiles/v20`
   - 运行 `core/scripts/run_profile_from_project_root.py`
   - 生成物保留 `FCStd / DXF / SVG / PNG / PDF / report`

4. 自动验收
   - 检查关键尺寸
   - 检查图面规则
   - 检查输出文件是否完整

5. 人工复核
   - 看图是否像正式工程图
   - 看中文、线宽、标注、标题栏是否清楚

6. 归档
   - 更新项目 `进度.md`
   - 更新项目 `日志.md`
