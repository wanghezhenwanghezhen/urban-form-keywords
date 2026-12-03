---
name: urban-form-keywords
description: 为城市建筑或景观清单判定建筑类别、空间构成与设计取向，按城市证据查历史和代表功能、按真实实体绑定共用设计手法，导出制作词卡或简明标签。
license: Apache-2.0
---

# 城市建筑与景观关键词

先读[原始规则](references/原始规则.md)和[生效修订](references/当前修订.md)。以当前候选版本和双指纹记录审核。每个 CLI 入口都会校验并读取本地规则。

1. 用 `python scripts/keywords.py classify 输入.json` 区分对象在地图的角色、地块组成和本次设计取向。缺少单位数量、主次或依据时补资料。查看[判定规则](references/selection.md)。
2. 用 `city 苏州` 查看一城的五组选择和逐条来源，用 `search 物流 --city 苏州` 追溯城市职能。制作城市包时维护本城参考和主题，用 `build-city 输入.json` 重编。
3. 用 `methods` 读取全城共用的 31 项，用 `suggest 输入.json` 取得当前地块可绑定的实体。对已有建筑核对实例，对新设计记录委托、范围与意图。
4. 用 `card 输入.json` 输出完整分类、实体、选择理由、控制对象、来源与指纹；`display 输入.json` 输出三项分类和两组词名。两组补充各可零至多选，历史成品卡可按原版本回读。

命令统一使用 Python 3.9+ 的 `scripts/keywords.py`，文件编码 UTF-8。详见[数据接口](references/contract.md)和[示例](references/example.json)。
