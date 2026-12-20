---
name: pcb-design
description: 按已核对的网表和叠层完成 PCB 设计，逐网布线并验收。
---

# PCB 执行顺序

接收板组、网表版本和接口定义。把纸面模块转成器件集合，再按孔位、接口观察面、约束区和返回路径重定实际位置。逐个核对 DNP、测试点和未转板对象。纸面黑框不得搬到板框、丝印或禁布区。 有原理图交接时查[原理图统一执行](../原理图统一执行.md)。

STM32 先按 [逐脚布局布线](../stm32-layout/SKILL.md) 确定朝向、去耦与逃线，再继续板级验收。

先读[项目执行约定](../执行约定.md)。嘉立创操作先执行 [JLC 前检](../jlc-eda-rules/SKILL.md)。

板上有 Buck、Boost 或四开关升降压时，在放件前执行[功率级布局步骤](../buckboost-layout/SKILL.md)第 3 节。只做 PCB 时沿用核准网表，若与示意拓扑不同先记录差异，不擅改原理图。

1. 先保存当前板及网络快照。比较同步预览的新增、删除、封装替换、网络变化。逐项核实意外删除和锁定器件变化。导入后按位号、物理焊盘、网络对照原理图。核对板厚、层序、铜厚、板框闭合和内槽。
2. 执行 [机械检查](../pcb-mechanical-clearance/SKILL.md) 和 [布局](../pcb-placement/SKILL.md)。在布线前画出电源流向、主要回流和敏感区。双层板预留连续回地通道，多层板逐层核实参考面、分割和换层回流。涉及高速网络时先按[高速互连核验](../pcb-differential-length/SKILL.md#高速互连逐组执行)确定拓扑、层与走线通道。
3. 先按目标板的时序、走线通道和电源约束确定优先级。普通网络可按 [电源回路](../pcb-power-routing/SKILL.md) → 时钟与采样 → [受约束线对](../pcb-differential-length/SKILL.md) → [普通线](../pcb-routing/SKILL.md) 的顺序逐网手工处理。每网完成执行 [回流检查](../pcb-ground-return/SKILL.md)。拥堵先重新评估布局。整理旧板时先按[逐段修线与回流复查](../pcb-routing/references/逐段修线与回流复查.md)建立同一范围的比较基线，按原有功能保留支路。
4. 重建覆铜，重新测量净距、回流、飞线、网表差异。逐层执行 板级检查表（本地资料）。复核丝印、装配和外形后执行 [联合验收](../hardware-design-review/SKILL.md)。

---

[Annmlo](https://github.com/Annmlo/SchematicPCBlayoutSkill) · [`LicenseRef-Annmlo-NoResale-1.0`](../../LICENSE)
