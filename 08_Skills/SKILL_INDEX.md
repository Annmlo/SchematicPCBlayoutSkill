# 低速硬件设计 Skill · 第一版

交给其他 AI 时，保留项目目录。复制下面这段话，替换括号内的任务。

> 先读 08_Skills/执行约定.md 和 08_Skills/hardware-design/SKILL.md。任务为【工程名、需求和交付范围】。若使用嘉立创 EDA，先回读当前工程有效规则，再逐项执行项目复核。逐网手工布线，不改规则。按工作单交付真实回读证据和未完成项。

首次练习用 [指示灯板](../10_设计范例/低速指示板/README.md)。新设计从总控开始。审图直接读取复核入口。基础布线、过孔、焊盘及板边合并在逐网布线和机械检查中。工作单见 [模板](../11_设计模板/工作单.md)。

|入口|用途|
|---|---|
|[hardware-design](hardware-design/SKILL.md)|硬件设计总控|
|[jlc-eda-rules](jlc-eda-rules/SKILL.md)|嘉立创 EDA 执行前检|
|[datasheet-analysis](datasheet-analysis/SKILL.md)|把手册变成连接表|
|[schematic-design](schematic-design/SKILL.md)|原理图设计|
|[schematic-drawing](schematic-drawing/SKILL.md)|原理图逐块绘制|
|[schematic-review](schematic-review/SKILL.md)|原理图复核|
|[pcb-design](pcb-design/SKILL.md)|低速 PCB 执行顺序|
|[pcb-placement](pcb-placement/SKILL.md)|布局与移动顺序|
|[pcb-routing](pcb-routing/SKILL.md)|逐网布线与几何检查|
|[pcb-mechanical-clearance](pcb-mechanical-clearance/SKILL.md)|机械干涉与板边|
|[pcb-power-routing](pcb-power-routing/SKILL.md)|电源布线|
|[pcb-ground-return](pcb-ground-return/SKILL.md)|接地与覆铜|
|[pcb-differential-length](pcb-differential-length/SKILL.md)|低速线对与长度约束|
|[low-speed-interface](low-speed-interface/SKILL.md)|低速外围连接|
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

本版以项目路径调用，未安装到全局。暂不含高速设计。专用芯片选型库、不同拓扑深度补偿设计、EDA 全流程实机验证和实板测试尚未完成。
