# 制作和审核接口

`classify` 接受 objectId、city、role、roleBasis、建筑/构筑物数量、占地或组团依据、orientation、orientationBasis。混合取向记录 localLineage、modernIntervention。单体、联体、组团、公园、广场、场地沿用现行判定。旧输入“古建筑”映射历史建筑，“自然景观”映射景观；原始取向在 classificationEvidence 保留。

`build-city` 接受 city、region、group、sources、cityReferences、cityTopics。sources 中含 id、title、url。cityTopics 含 id、keyword、group、origin、orientations、basis、applicableEntityKinds、evidenceIds。每个本城主题须引用该城有据参考。共用选项以 catalog/directions.json 为准。派生 terms 随资料更新重算；编制者修改资料后省略旧 terms。methods 可省略，也可按预制顺序提供31个 id。返回 city/5，read-city 可按原版本读回归档包。city/search 支持独立检索城市参考；methods 可查通用词库及其来源。

`suggest` 根据取向和命名实体返回可选词及目标编号。由 `card` 生成 card/5。prototypes、methods 可以省略或为空数组。有选择时 entities 至少含一个主体。每个实体给 id、kind、name、role；局部取向需提供相应 orientationBasis。原型绑定含 id、entity、basis 和 instanceEvidence，其中 city、value、source、type、verification、application、guidance 必填，period、lineage、destination 按证据提供。城市资料与单栋实例证据分别保存。创作委托应在来源和验证说明中标明设计意图，既有建筑的流派认定需有记录。手法绑定用 id、entity、basis、可选 weight，同一实体的容积率高、低互斥；可组合不同且相容的手法。每个手法控制种类可从 methods 的 applicableEntityKinds 读取。card 和 display 支持回读 card/1 至 card/5 的归档成品，保留原指纹。旧版选词输入含已取消的选项时应在原标签中重放或重新选词。

离线 review/5 的结论按 version、catalogSha256、rulesSha256 和城/词稳定编号保存。历史意见可从原浏览器导出，不能用于批准新候选。
