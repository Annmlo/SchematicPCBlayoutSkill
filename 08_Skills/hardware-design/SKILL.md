---
name: hardware-design
description: 按任务组织原理图、PCB、复核与交付。单项任务只进入对应阶段。
---

# 硬件设计总控

识别高速接口和时序敏感网络，按[高速互连核验](../pcb-differential-length/SKILL.md#高速互连逐组执行)逐组记录约束、端点和证据。

涉及原理图先读[原理图统一执行](../原理图统一执行.md)。先给任务标明仅学习、审图、新画、整理、原样复现或 PCB。整理只改变表达。原理图优先完成分区和端点表。没有用户要求不得自动转板。给下个执行者交付板组、页 UUID、允许改变的对象、实际网表和未决项。

<!--  		     	 			    		 	   	   	 	 		  	  			 	 				  	 	  	 	  	 	  	   			   			  	  		     			 	 		 	 				 		 		   			 	  	  	 	 -->

涉及样板复现、嘉立创训练集或借鉴原理图与 PCB 画法时，先用[图板研读与复现](../jlc-drawing-replay/SKILL.md)核对同版图板，再返回当前设计阶段。只读任务不修改工程。

STM32 项目按阶段进入 [原理图与引脚分配](../stm32-schematic/SKILL.md) 和 [逐脚布局布线](../stm32-layout/SKILL.md)。

开关电源任务先选[功率级接线与布板](../buckboost-layout/SKILL.md)中的对应拓扑。控制器或控制板直接执行[驱动与采样](../power-controller/SKILL.md)。已确定的步骤不重复。

先读[项目执行约定](../执行约定.md)。嘉立创操作先执行 [JLC 前检](../jlc-eda-rules/SKILL.md)。

已有板改版、替料降本、旧板修线、交厂或首板验收先进入[改版与交付](../pcb-revision-release/SKILL.md)。新设计把口头目标拆成必需、可选、暂不做和可观察的验收结果，区分已确认与推测。

1. 先写一行交付目标。已有工程先读现状与已有差异。复刻时冻结参考文件，分别登记源和目标，禁止把参考窗口当作编辑目标。
2. 画电源树和信号框图。每条电源轨记录最小、典型、最大电压与同时工作的负载，峰值另列。有共享上游、充电或多级转换时先算[整板供电预算](../power-design/references/整板供电预算.md)。每条接口记录两端方向、电平、参考地和上电先后。按 [手册提取](../datasheet-analysis/SKILL.md) 建立引脚表。
3. MCU 读取 [最小系统](../../000_JLC/MCU-Layout-Skills/mcu-minimum-system/SKILL.md)。电源进入 [DC-DC](../power-design/SKILL.md)。外围读 [接口](../peripheral-interface/SKILL.md)。把结果交给 [原理图](../schematic-design/SKILL.md)。
4. 原理图通过后才同步新设计到 [PCB](../pcb-design/SKILL.md)。审查已有板可直接从板和现有网表开始。只复刻时保留原有问题并另列，不擅改原设计。
5. 执行 [联合验收](../hardware-design-review/SKILL.md)。交付真实文件路径与未决项。若没有可操作编辑器，交付引脚表、连线表及布局计划，明确标记未写入 EDA。

---

[Annmlo](https://github.com/Annmlo/SchematicPCBlayoutSkill) · [`LicenseRef-Annmlo-NoResale-1.0`](../../LICENSE)
