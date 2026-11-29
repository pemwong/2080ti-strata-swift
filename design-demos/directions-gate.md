# 设计方向门 · README 视觉（huashu-design 三方向门留痕）

> 记录本仓库 README 视觉设计的「三方向初稿 → 用户选定」过程，符合 huashu-design 三方向门纪律（任何新设计先出三方向真初稿、选定后才执行）。

- **任务**：README 顶部 banner + 整体门面「专业美观」
- **媒介**：GitHub README.md（markdown + 白名单内联 HTML，不能自定义 CSS/JS）→ 落地点 = 顶部 banner 图 + badge 行 + TOC + 嵌图 + 表格
- **初稿（三方向真图，豆包 Seedream 5.0 生成）**：
  - 方向 A · 硬核终端控制台风：深炭黑底 + 绿荧光终端曲线 + 等宽大标题（深色主题最出彩）
  - 方向 B · 硬件工程蓝图风：深蓝网格 + 显卡 PCB 线稿 + 工程标注（最贴「魔改 22G 硬件」叙事）
  - 方向 C · 极简数据仪表盘风：米白底 + 超大 61.1 tok/s + 向上折线（浅色主题协调、最耐看）
- **选定**：**方向 C**（推荐项；GitHub 浅色主题下最协调、技术圈最耐看）
- **选定后执行**：README.md / README.zh-CN.md 顶部嵌 `assets/banner.webp`（方向 C）+ 规范 badge 行 + TOC + 嵌两张 SVG 图表 + 表格美化；删除一条语义不匹配的未核实外链
- **正式版打磨**：嵌 banner → badge/TOC 校验 → 锚点核对（多轮）

> 选定版 banner 见 `assets/banner.webp`（方向 C）；三张方向初稿图是生成过程产物，未纳入仓库；选定模板见 `cloud-readme-template.md`。
