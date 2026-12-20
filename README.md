# SchematicPCBlayoutSkill

[`LicenseRef-Annmlo-NoResale-1.0`](LICENSE) · [`v1.1.1`](CHANGELOG.md) · [Annmlo](https://github.com/Annmlo)

用于嘉立创 EDA 专业版的原理图绘制、复核与 PCB 设计 Skill。把工程中的画法拆成可执行的步骤，让下一次设计有可参考的版式、端点表和验收记录。

[从这里开始](08_Skills/原理图统一执行.md) · [全部 Skill](08_Skills/SKILL_INDEX.md) · [更新记录](CHANGELOG.md) · [版本核验](provenance/README.md)

![STM32F103C8T6 单页黑框试排](10_设计范例/统一原理图画法/A4试排示意.png)

## 选择任务

|想做什么|从哪里开始|
|---|---|
|设计 PCB|[硬件设计总控](08_Skills/hardware-design/SKILL.md)与[工程执行约定](08_Skills/执行约定.md)|
|核对高速接口、存储器与差分线|[高速互连逐组执行](08_Skills/pcb-differential-length/SKILL.md#高速互连逐组执行)|
|画一张原理图|[统一执行](08_Skills/原理图统一执行.md)、[图幅和分页](08_Skills/schematic-drawing/references/图幅与分页.md)、[逐步落图](08_Skills/schematic-drawing/references/逐步落图.md)|
|画 STM32 最小系统|[引脚分配](08_Skills/stm32-schematic/SKILL.md)、[初排到成图](08_Skills/jlc-drawing-replay/references/从初排到成图.md)、[针位与标签复查](08_Skills/schematic-review/references/排针与标签复查.md)|
|布局、布线及复核|[摆件](08_Skills/pcb-placement/SKILL.md)、[手工布线](08_Skills/pcb-routing/SKILL.md)、[回流](08_Skills/pcb-ground-return/SKILL.md)、[工程审查](08_Skills/hardware-design-review/SKILL.md)|
|建立自己的样板库|[七层研读流程](08_Skills/jlc-drawing-replay/SKILL.md)和[配套数据说明](DATA.md)|

## 先跑一个离线例子

通过 Git 克隆或下载完整源码，保留目录结构。打开根目录，在 PowerShell 里运行以下命令。需要 Python 3.11 或更新版本。这三条都不会写入 EDA。

~~~powershell
$s = '08_Skills/jlc-drawing-replay/scripts'
$ex = '10_设计范例/统一原理图画法'
python -B -X utf8 "$s/sheet_plan.py" check "$ex/F103_A3/分区.json"
python -B -X utf8 "$s/sheet_plan.py" check "$ex/F103_A4/分区.json"
python -B -X utf8 "$s/test_sheet_style.py"
~~~

两个分区示例都应报告 9 个模块、10 组内容外界。`PLAN_ONLY` 只核验纸面安排。没有原始工程的测试会明确跳过。实绘前先锁定目标工程、核准端点与可修改范围，操作后按[原理图执行单](11_设计模板/原理图执行单.md)复验。

## 交给 AI

> 先读 AGENTS.md 和 08_Skills/原理图统一执行.md。只执行我要求的阶段。先确认目标和端点，按实际模块数量选图幅，最小系统同页，近线直连，使用电源地符号。只优化画法时冻结电路和规则，逐脚复核并说明没有验证的部分。

## 使用范围

允许用这些 Skill 接单、做商业设计、生产和销售自己的产品。未经另行书面许可，不得将 Skill 本身或实质部分原样、改名、翻译或重新打包收费出售。免费再分发须保留署名和许可，修改版须说明变更。完整条款见 [LICENSE](LICENSE)。

仓库含 23 个主 Skill、2 个 MCU 配套 Skill、分区示例与辅助脚本。训练工程、私有网表、用户会话、完整历史快照和厂商资料未随仓库分发。使用边界与本地依赖见 [DATA.md](DATA.md)。
