---
name: hardware-design-review
description: 复核电路、PCB、装配、生产文件和未验证事项。
---

# 联合验收与交付

识别高速接口和时序敏感网络，按[高速互连核验](../pcb-differential-length/SKILL.md#高速互连逐组执行)逐组记录约束、端点和证据。

涉及原理图先读[原理图统一执行](../原理图统一执行.md)。先确定本次授权的验收范围。将图面可读、网表一致、电气适用、PCB、制造和实测独立给结论。逐项指向原始证据。整板同名接口先查板组和对端脚，不能只看连接器位号。仅审图时列出建议，保留工程状态。

先读[项目执行约定](../执行约定.md)。嘉立创操作先执行 [JLC 前检](../jlc-eda-rules/SKILL.md)。

1. 固定同一版本，按 [原理图复核](../schematic-review/SKILL.md) 对照原理图与 PCB 物理焊盘集合。记录新增、遗漏、换脚、替代封装和 DNP。机械焊盘和内部短接脚按文档单独核实。交厂前沿每个共用入口核实本版的并发负载与能力依据。即使电源未改，若缺适用于本版的证据，也要重算[整板供电预算](../power-design/references/整板供电预算.md)。
2. 已授权改板时重建覆铜再运行原生 DRC。只审查时只读同版填充铜和报告，无法确认其有效性时标 UNKNOWN。另查飞线和禁布。逐条填写 PCB 复核（本地资料）。原有警告与新增警告分别记录。零飞线不能证明极性、机械和功能正确。按适用性检查[逐段修线与回流复查](../pcb-routing/references/逐段修线与回流复查.md)第 4 节、[线束逐针核对](../peripheral-interface/references/线束逐针核对.md)与[空白板首烧与恢复](../schematic-design/references/空白板首烧与恢复.md)。
3. 生产交付时用独立查看器回看 Gerber 层序、外形、内槽、阻焊、钢网、钻孔与电镀属性。BOM 和坐标按位号核对实装、面别、原点、旋转及 1 脚。版本变化后重新导出。按[制造交付](../pcb-revision-release/references/替料与制造交付.md)第 2 至 4 节核冻结源、实际压缩包和放行阶段。
4. 输出已通过项、待修项、未知项与证据。缺少样板时首板电源、启动、下载、温升和接口功能均列待测。不要自动下单、发布或外发。

---

[Annmlo](https://github.com/Annmlo/SchematicPCBlayoutSkill) · [`LicenseRef-Annmlo-NoResale-1.0`](../../LICENSE)
