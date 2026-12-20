# 更新记录

已发布的版本保留对应 Git 记录。新增版本写在最前面。历史上没有标签的两次更新按提交标识列出。

## [1.1.1] — 2026-12-20

- 取消对整板速度的限制。新增高速互连分组、参考面、阻抗和时序核验步骤，补充 RK3576 的 DDR PHY 与 LPDDR5 跨页追踪示例。
- 外围接口入口改为 [peripheral-interface](08_Skills/peripheral-interface/SKILL.md)。旧版调用方请更新目录名和 Skill 名。
- 保留具体样板和晶振的速度说明。样板经验与目标板实测结果分别记录。

## [1.1.0] — 2026-12-20

### 新增

- 收录图板研读与复现 Skill，按电路理解、原理图构图、PCB 空间规划、摆放、手工布线、视觉与纠错分层说明。
- 增加 STM32 单页开发板的 A3 和 A4 示例、相向排针核对、图幅预算、分区检查、逐项网标复核和网表比较。
- 提供原理图执行单、工程工作单和两个 MCU 配套 Skill。
- 增加独立的版本核验工具、公钥和签名清单。

### 改进

- 为 23 个主入口和两个 MCU 配套入口统一任务边界。使用黑色细框和左上题名，按功能和实际图幅组织页面。
- 记录从芯片两侧铺满引线到右侧独立排针区的调整过程。通过实际端点复核针序、间距与地符号净空。
- 将离线试排、原生图面、网表、检查报告和保存状态分别验收。保留缺失证据与未执行项。

### 修正

- 取消把固定框数当作分页依据的旧示例用法。最小系统留在一页，复杂系统按完整子系统划分。
- 修复针脚坐标的浮点误判，补充地横杠与相邻导线接触的反例。
- 对公开版本标注专用数据依赖，提供不需要训练工程的离线练习。

### 许可

本版采用 [`LicenseRef-Annmlo-NoResale-1.0`](LICENSE)。允许使用 Skill 开展收费服务和商业设计。限制转售 Skill 本身或实质部分。历史版本的条款不因本次更新而改变。

## [2026-12-14](https://github.com/Annmlo/SchematicPCBlayoutSkill/commit/d23abc2d8f6e8f285b87fc410d8aa5f927030a08)

改用 `08_Skills` 源码目录维护原理图与 PCB 设计 Skill，移除旧压缩包。

## [V1.0](https://github.com/Annmlo/SchematicPCBlayoutSkill/commit/ec6e787) — 2026-12-13

首次以压缩包形式提交 Skill。

[1.1.0]: https://github.com/Annmlo/SchematicPCBlayoutSkill/compare/d23abc2d8f6e8f285b87fc410d8aa5f927030a08...v1.1.0

[1.1.1]: https://github.com/Annmlo/SchematicPCBlayoutSkill/compare/v1.1.0...v1.1.1
