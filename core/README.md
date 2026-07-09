---
title: CAD-first Core
created: 2026-05-10
updated: 2026-05-10
tags:
  - core
  - CAD
  - workflow
---

# Core

这里放通用运行器和不依赖具体图种的逻辑。

当前最重要的入口是：

- `scripts/run_profile_from_project_root.py`

它负责：

- 读取 profile manifest
- 解析项目根目录
- 调用 build
- 调用 validate
- 保持流程一致
