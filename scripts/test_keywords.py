import copy
import unittest
from keywords import build_city, palette_for, ROOT, card, city_pack, display, entities, fingerprint, read, rule_fingerprint, selection, suggest


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.shop=read(ROOT/"references/example.json")

    def test_five_categories_and_unknown_role(self):
        for role,expected in [("地标识别","地标建筑"),("店铺经营","商店建筑"),("居住生活","居民区"),("公共开放景观","公共景观"),("背景配景","装饰建筑")]:
            self.assertEqual(selection(dict(self.shop,role=role))[0]["建筑类别"],expected)
        self.assertTrue(selection(dict(self.shop,role=""))[1])

    def test_six_spaces_and_mixed(self):
        for changes,expected in [({}, "单体"),({"buildings":3,"modularContinuous":True,"moduleInterface":"同跨沿街单元接续"},"联体"),
                ({"buildings":3,"groupRelation":"两门一殿沿轴递进"},"组团"),({"placeUse":"公园","buildings":0,"structures":1},"公园"),
                ({"placeUse":"广场","buildings":0,"structures":1},"广场"),({"placeUse":"广场","buildings":0,"structures":0},"场地"),
                ({"placeUse":"广场","buildings":0,"structures":None},None),({"largeFootprint":False},None),
                ({"buildings":3,"groupRelation":"内院组团","modularContinuous":True,"moduleInterface":"共墙"},None)]:
            self.assertEqual(selection(dict(self.shop,**changes))[0]["空间构成"],expected)

    def test_optional_dimensions_and_ui_names(self):
        out=card(dict(self.shop,methods=[]))
        self.assertEqual((out["城市特色"],out["设计补充"]),([],[]))
        no_entities=card(dict(self.shop,entities=[],methods=[],prototypes=[]))
        self.assertEqual(no_entities["entities"],[])
        self.assertEqual(display(out),display(no_entities))
        ui=display(out)
        self.assertEqual(len(ui),5)
        self.assertEqual(ui["设计补充"],[])
        from review import sample_cards
        shop=next(s for s in sample_cards() if "上海" in s["name"])
        self.assertEqual(len(shop["display"]["设计补充"]),1)
        self.assertEqual(shop["card"]["设计补充"][0]["notes"]["control_target"],"书店西侧临街立面")
        self.assertTrue(shop["card"]["设计补充"][0]["notes"]["methodSelectionBasis"])

    def test_entities_and_local_controls(self):
        m=next(i for i in palette_for(city_pack("上海")) if i["notes"]["control_target"]=="建筑立面")
        wrong={"entity":"house","id":m["id"],"basis":"误用在建筑主体"}
        with self.assertRaises(ValueError):
            card(dict(self.shop,methods=[wrong]))
        with self.assertRaises(ValueError):
            entities(dict(self.shop,buildings=0))
        with self.assertRaises(ValueError):
            card(dict(self.shop,methods=[dict(wrong,entity="west")]*2))
        with self.assertRaises(ValueError):
            card(dict(self.shop,modernIntervention=""))

    def test_open_site(self):
        s=dict(self.shop,city="未收录的城市",role="公共开放景观",buildings=0,structures=0,placeUse="开放场地",orientation="现代建筑",
               orientationBasis="学校运动地面的现代几何分区",entities=[{"id":"track","kind":"操场","name":"跑道内场","role":"主体"}],
               methods=[{"entity":"track","id":"sports-zones","basis":"场线分隔球场和集散活动面"}])
        with self.assertRaises(ValueError):card(s)
        s["methods"]=[]
        self.assertEqual(card(s)["空间构成"],"场地")
        self.assertEqual(suggest(s)["手法候选"],[])

    def test_city_boundaries_and_versions(self):
        all_cities=read(ROOT/"catalog/cities.json")
        for p in all_cities:
            self.assertEqual(p["rulesSha256"],rule_fingerprint())
        p=city_pack("北京")
        t=next(v for v in p["terms"] if v["keyword"]=="传统建筑类型")
        instance={"city":"北京","value":"胡同四合院","verification":"平面可辨前院与南北房。","source":"样例平面图1","type":"街巷院宅","lineage":"合院住宅","application":"主体布局","guidance":"沿胡同接入院门。"}
        chosen={"id":t["id"],"entity":"house","basis":"总图可辨胡同院落","instanceEvidence":instance}
        f=dict(self.shop,city="北京",orientation="古建筑",orientationBasis="样例院宅平面有据",
               prototypes=[chosen],methods=[])
        c=card(f)
        self.assertEqual(c["城市特色"][0]["notes"]["instanceEvidence"],instance)
        self.assertEqual(c["catalogSha256"],fingerprint())
        for kind in ("建筑立面","水体","操场"):
            fixture=dict(f,entities=[*f["entities"],{"id":"other","kind":kind,"role":"次要","name":"错误控制部位"}],
                         prototypes=[dict(chosen,entity="other")])
            with self.assertRaises(ValueError):card(fixture)
        with self.assertRaises(ValueError):card(dict(f,city="苏州"))
        different=dict(instance,period="清代",source="教学用测绘图2",type="两进院宅")
        pair=dict(f,buildings=2,groupRelation="东院与西院分列街口",entities=[*f["entities"],{"id":"east","kind":"建筑主体","role":"主体","name":"东院"}],
                  prototypes=[chosen,dict(chosen,entity="east",instanceEvidence=different)])
        full=card(pair)
        self.assertEqual(display(full)["城市特色"],["传统建筑类型"])
        one,two=[t["notes"]["instanceHierarchy"] for t in full["城市特色"]]
        self.assertNotIn("period",one)
        self.assertEqual(two["period"],"清代")
        self.assertNotEqual(one["type"],two["type"])

    def test_historic_bridge_in_natural_park(self):
        t=next(t for t in city_pack("苏州")["terms"] if t["keyword"]=="地方营造体系")
        e={"id":"bridge","kind":"桥梁","role":"次要","name":"北岸石梁桥",
           "orientation":"古建筑","orientationBasis":"实例图中石梁搁在两侧桥台上。"}
        f={"objectId":"mixed-park","city":"苏州","role":"公共开放景观","roleBasis":"公园规划",
           "placeUse":"公园","buildings":0,"structures":1,"orientation":"自然景观","orientationBasis":"主要由山水和植被组织",
           "entities":[{"id":"ground","kind":"景观整体","role":"主体","name":"园内山水"},e]}
        suggestions=suggest(f)
        bridge=next(row for row in suggestions["城市候选"] if row["id"]==t["id"])
        self.assertEqual(bridge["entities"],["bridge"])
        mixed=dict(f,entities=[*f["entities"],{"id":"track","kind":"操场","role":"次要","name":"园旁运动场"}])
        water_garden=next(row for row in suggest(mixed)["城市候选"] if row["keyword"]=="城市景观")
        self.assertEqual(water_garden["entities"],["ground"])
        evidence={"city":"苏州","value":"石梁桥石作","source":"测试图 BR-02","type":"石梁桥","application":"北岸跨水段","guidance":"按已核桥台间距支承石梁。",
                  "verification":"图中可辨石质桥面与支点。"}
        f["prototypes"]=[{"id":t["id"],"entity":"bridge","basis":"实例详图有此桥","instanceEvidence":evidence}]
        c=card(f)
        self.assertEqual(c["设计取向"],"景观")
        self.assertEqual(c["城市特色"][0]["notes"]["instanceHierarchy"]["orientation"],"历史建筑")
        del e["orientationBasis"]
        with self.assertRaises(ValueError):card(f)

    def test_reference_guard(self):
        from unittest.mock import patch
        from pathlib import Path
        from city_catalog import read_rules
        original_reader=Path.read_bytes
        for name,reason in (("原始规则.md","原始规则"),("当前修订.md","当前修订")):
            def edited(path):
                content=original_reader(path)
                return content+b" tamper" if path.name==name else content
            with patch.object(Path,"read_bytes",edited):
                with self.assertRaisesRegex(ValueError,reason):
                    read_rules(ROOT)

    def test_catalog_counts_evidence_and_words(self):
        p=city_pack("北京")
        self.assertEqual(build_city(p),p)
        self.assertEqual(len({m["id"] for m in p["methods"]}),31)
        self.assertEqual(len({t["id"] for t in p["terms"]}),20)
        self.assertEqual(len({t["group"] for t in p["terms"]}),5)
        self.assertIn("胡同四合院",[t["keyword"] for t in p["cityReferences"]])
        for field in ("terms","methods","cityTopics"):
            with self.assertRaises(ValueError):build_city({**p,field:p[field][:-1]})
        bad=copy.deepcopy(p);bad["cityTopics"][0]["evidenceIds"]=["missing"]
        with self.assertRaises(ValueError):build_city(bad)
        order=copy.deepcopy(p);order["methods"].reverse()
        with self.assertRaises(ValueError):build_city(order)

    def test_global_methods_and_local_function(self):
        methods=palette_for(city_pack("北京"))
        self.assertEqual([m["keyword"] for m in methods], [m["keyword"] for m in palette_for(city_pack("苏州"))])
        self.assertEqual([m["id"] for m in methods], [m["id"] for m in palette_for(None)])
        t=next(t for t in city_pack("苏州")["terms"] if t["keyword"]=="物流仓库")
        facts=dict(self.shop,city="苏州",orientation="功能建筑",orientationBasis="测试委托用作入库转运。",
                   prototypes=[{"id":t["id"],"entity":"house","basis":"测试地块的仓储委托",
                       "instanceEvidence":{"city":"苏州","value":"中转仓","type":"单层仓库","source":"测试任务委托 S-7",
                       "verification":"模拟清单指定此地块作仓储。","application":"收发货区","guidance":"按任务提供的卸货位组织出入口。"}}])
        c=card(facts)
        self.assertEqual(c["建筑类别"],"商店建筑")  # Its existing map role is independent of the production topic.
        self.assertTrue(c["城市特色"][0]["notes"]["sources"])
        facts["prototypes"][0]["instanceEvidence"]["city"]="北京"
        with self.assertRaises(ValueError):card(facts)

    def test_street_entity_and_facade_scope(self):
        m=next(t for t in palette_for(None) if t["keyword"]=="鱼骨式")
        facts=dict(self.shop,entities=self.shop["entities"]+[{"id":"grid","kind":"街网","name":"示例支路网","role":"次要"}])
        facts["methods"]=[{"id":m["id"],"entity":"grid","basis":"在示例支路层组织主脊和支路。"}]
        self.assertEqual(card(facts)["设计补充"][0]["notes"]["target_kind"],"街网")
        facts["methods"][0]["entity"]="west"
        with self.assertRaises(ValueError):card(facts)

    def test_legacy_card_cli(self):
        import json, subprocess, sys
        file=ROOT/"references/归档词卡-rc3.json"
        old=read(file)
        self.assertEqual(old["version"],"1.0.0-rc.3")
        self.assertTrue(old["城市特色"][0]["notes"]["instanceEvidence"])
        for cmd,expected in [("card",old),("display",display(old))]:
            result=subprocess.check_output([sys.executable,"-B",str(ROOT/"scripts/keywords.py"),cmd,str(file)])
            self.assertEqual(json.loads(result),expected)

    def test_shared_direction_separate_evidence(self):
        from review import sample_cards
        first, second=sample_cards()[-2:]
        a=first["card"]["城市特色"][0]
        b=second["card"]["城市特色"][0]
        self.assertEqual(a["id"],b["id"])
        self.assertNotEqual(a["notes"]["instanceEvidence"]["source"],b["notes"]["instanceEvidence"]["source"])
        self.assertNotEqual(a["notes"]["value"],b["notes"]["value"])
        self.assertNotEqual(a["notes"]["city_or_region"],b["notes"]["city_or_region"])

if __name__=="__main__":
    unittest.main()
