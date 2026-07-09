---
title: v20 稳定复用 SOP
created: 2026-05-10
updated: 2026-05-10
tags:
  - SOP
  - FreeCAD
  - CAD
---

# v20 稳定复用 SOP

1. 收资料
   - Word / 参考图 / 客户批注 / 历史图
   - 按“最新明确修改 > Word > 参考图 > 旧版”排优先级

2. 写 spec
   - 写进 `02_迭代/v20/输入/workshop_layout_spec.json`
   - 样式要求写进 `02_迭代/v20/输入/reference_style_spec.json`
   - 不确定内容写 `待确认`

3. 出图和验收
   - 用通用入口运行 `--profile v20`
   - 不再直接绑定任何单一客户案例

```powershell
python .\core\scripts\run_profile_from_project_root.py --project-root "<项目根目录>" --profile v20
```

4. 重点验收
   - 无 hatch
   - 无内部贯穿线
   - 外侧尺寸线完整
   - 轴号圈靠近厂区
   - `validation` 通过

5. 归档
   - 更新项目 `进度.md`
   - 更新项目 `日志.md`
