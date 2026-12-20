# 硬件设计 Skill · 统一画法版

公开版先看[运行条件与资料范围](../DATA.md)。标有“本地资料”的步骤依赖使用者自己的工程库。许可见 [`LicenseRef-Annmlo-NoResale-1.0`](../LICENSE)。

**新对话入口**　先读[原理图统一执行](原理图统一执行.md)，照[图纸工作单](../11_设计模板/原理图执行单.md)填写当前目标的真实证据。打开[A4 试排示意](../10_设计范例/统一原理图画法/A4试排示意.png)。

先读[原理图画法硬要求](原理图画法硬要求.md)。全在线写入，最小系统单页。历史回归样本从[实战步骤和可运行示例](jlc-drawing-replay/references/多页主控与去耦实战.md)进入，按[绘图](schematic-drawing/SKILL.md)和[复核](schematic-review/SKILL.md)分别执行。

图板自检、纠错与复验见[第七层手册](jlc-drawing-replay/references/第七层自检与纠错.md)、互动练习（本地资料）和待查目录（本地资料）。

标题、位号、接口丝印与留白见[第六层排版手册](jlc-drawing-replay/references/第六层视觉审美.md)和文字图册（本地资料）。

手工布线研读见[第五层实操](jlc-drawing-replay/references/第五层手工布线.md)和逐网对照（本地资料）。

逐件摆放可查[第四层手册](jlc-drawing-replay/references/第四层器件摆放决策.md)和焊盘朝向对照（本地资料）。

交给其他 AI 时，保留项目目录。复制下面这段话，替换括号内的任务。

> 先读 08_Skills/执行约定.md 和 08_Skills/hardware-design/SKILL.md。任务为【工程名、需求和交付范围】。若使用嘉立创 EDA，先回读当前工程有效规则，再逐项执行项目复核。逐网手工布线，不改规则。按工作单交付真实回读证据和未完成项。

首次练习用 指示灯板（本地资料）。新设计从总控开始。审图直接读取复核入口。基础布线、过孔、焊盘及板边合并在逐网布线和机械检查中。工作单见 [模板](../11_设计模板/工作单.md)。

读懂样板先用[第一层电路理解](jlc-drawing-replay/references/第一层电路理解.md)与按类别查工程（本地资料）。

图纸排版先用[第二层原理图构图](jlc-drawing-replay/references/第二层原理图构图.md)和逐页量测目录（本地资料）。

规划板面先读[第三层 PCB 空间规划](jlc-drawing-replay/references/第三层PCB空间规划.md)，对照逐板目录（本地资料）核查机械、正反面与通道。

实图练习可在图板对照页（本地资料）点选位号，结合原理图和 PCB 对照研读（本地资料）看具体操作，或按用途选工程（本地资料）。

|入口|用途|
|---|---|
|[hardware-design](hardware-design/SKILL.md)|硬件设计总控|
|[jlc-eda-rules](jlc-eda-rules/SKILL.md)|嘉立创 EDA 执行前检|
|[jlc-drawing-replay](jlc-drawing-replay/SKILL.md)|人类画法研读、逐图元查证、样板复现和回读|
|[datasheet-analysis](datasheet-analysis/SKILL.md)|把手册变成连接表|
|[schematic-design](schematic-design/SKILL.md)|原理图设计|
|[schematic-drawing](schematic-drawing/SKILL.md)|原理图逐块绘制|
|[schematic-review](schematic-review/SKILL.md)|原理图复核|
|[pcb-design](pcb-design/SKILL.md)|PCB 执行顺序|
|[pcb-placement](pcb-placement/SKILL.md)|布局与移动顺序|
|[pcb-routing](pcb-routing/SKILL.md)|逐网布线与几何检查|
|[pcb-mechanical-clearance](pcb-mechanical-clearance/SKILL.md)|机械干涉与板边|
|[pcb-power-routing](pcb-power-routing/SKILL.md)|电源布线|
|[pcb-ground-return](pcb-ground-return/SKILL.md)|接地与覆铜|
|[pcb-differential-length](pcb-differential-length/SKILL.md)|高速互连、线对与长度约束|
|[peripheral-interface](peripheral-interface/SKILL.md)|外围连接|
|[buckboost-layout](buckboost-layout/SKILL.md)|Buck、Boost、四开关原理图与功率布板|
|[power-controller](power-controller/SKILL.md)|控制器、驱动、自举、反馈和采样|
|[power-design](power-design/SKILL.md)|低压电源设计与计算|
|[spice-simulation](spice-simulation/SKILL.md)|仿真与验证|
|[pcb-revision-release](pcb-revision-release/SKILL.md)|改版、替料降本、制板与首板验收|
|[hardware-design-review](hardware-design-review/SKILL.md)|联合验收与交付|
|[stm32-schematic](stm32-schematic/SKILL.md)|STM32 原理图与引脚分配|
|[stm32-layout](stm32-layout/SKILL.md)|STM32 摆件、扇出、过孔与铺铜|
|[mcu-minimum-system](../000_JLC/MCU-Layout-Skills/mcu-minimum-system/SKILL.md)|已有 MCU 最小系统|
|[mcu-layout-basics](../000_JLC/MCU-Layout-Skills/mcu-layout-basics/SKILL.md)|已有 MCU 布局基础|

本版以项目路径调用，未安装到全局。涉及高速接口时先读[高速互连核验](pcb-differential-length/SKILL.md#高速互连逐组执行)。专用芯片选型库、不同拓扑深度补偿设计、EDA 全流程实机验证和实板测试尚未完成。
