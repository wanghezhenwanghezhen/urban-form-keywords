"""Offline keyword selection and versioned handoff for city assets. Python 3.9+."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from city_catalog import compile_pack, read_rules, required_text

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "catalog"
BASE = ("建筑类别", "空间构成", "设计取向")
ROLES = {"地标识别":"地标建筑","店铺经营":"商店建筑","居住生活":"居民区",
         "公共开放景观":"公共景观","背景配景":"装饰建筑","配套设施":"装饰建筑"}
BUILDING = {"建筑主体","建筑立面","建筑入口","建筑基座","屋顶","店招","新旧交接面"}
STRUCTURE = {"构筑物","艺术装置","桥梁"}
BUILDING.update({"建筑外支撑","露台","木构架"})
LAND = {"建设地块","聚落","街坊","街网","城市轴线","广场空间","景观视轴","种植床","遗址本体","灌溉设施","景观整体","绿地","操场","铺装","地形","水体","路径"}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def demand(ok, message):
    if not ok:
        raise ValueError(message)


def text_field(value):
    return isinstance(value, str) and bool(value.strip())


def taxonomy():
    return read(DATA/"taxonomy.json")


def fingerprint():
    files = sorted(DATA.glob("*.json"))
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.name.encode()+b"\0"+path.read_bytes().replace(b"\r\n",b"\n")+b"\0")
    return digest.hexdigest()


def rule_fingerprint():
    digest = hashlib.sha256()
    read_rules(ROOT)
    for name in ("references/原始规则.md","references/当前修订.md","scripts/city_catalog.py","SKILL.md","references/selection.md","references/contract.md","catalog/taxonomy.json",
                 "catalog/directions.json","catalog/methods.json","scripts/keywords.py"):
        digest.update(name.encode()+b"\0"+(ROOT/name).read_bytes().replace(b"\r\n",b"\n")+b"\0")
    return digest.hexdigest()


def build_city(draft):
    return compile_pack(draft, read(DATA/"methods.json"), taxonomy()["version"], rule_fingerprint(), read(DATA/"directions.json"))



def city_packs():
    packs = read(DATA/"cities.json")
    current = rule_fingerprint()
    version = taxonomy()["version"]
    demand(all(p.get("rulesSha256")==current and p.get("version")==version for p in packs),
           "城市词包所用规则与当前 Skill 不一致，请重编后使用")
    return packs


def city_pack(city):
    matches = [p for p in city_packs() if p["city"] == city]
    demand(len(matches)==1, f"城市未收录或名称不唯一：{city}")
    return matches[0]


def normalized_orientation(value):
    return {"古建筑":"历史建筑","自然景观":"景观"}.get(value,value)


def selection(f):
    rules = taxonomy()
    role = f.get("role")
    category = ROLES.get(role)
    issues = []
    if not category or not text_field(f.get("roleBasis")):
        category = None
        issues.append("需提供地图主要角色及清单依据。")
    b, s = f.get("buildings"), f.get("structures")
    for name, val in (("buildings",b),("structures",s)):
        demand(val is None or type(val) is int and val >= 0, f"{name} 需为非负整数或 null")
    use = f.get("placeUse")
    demand(use in (None,"建筑用地","公园","广场","开放场地"),"placeUse 超出约定")
    for name in ("modularContinuous","largeFootprint"):
        demand(f.get(name) is None or isinstance(f[name],bool), f"{name} 需为布尔值")
    space = None
    if b == 0 and s == 0:
        space = "场地"
    elif use == "公园":
        if (b or 0)>0 or (s or 0)>0:
            space = "公园"
    elif use == "广场":
        if b == 0 and (s or 0)>0:
            space = "广场"
    elif use != "开放场地":
        modular = f.get("modularContinuous") is True and text_field(f.get("moduleInterface"))
        units = (b or 0)+(s or 0)
        grouped = units>=2 and text_field(f.get("groupRelation"))
        single = b==1 and f.get("largeFootprint") is True
        if modular and units>0:
            if grouped:
                space = f.get("primaryOrganization")
                demand(space in (None,"联体","组团"),"复合布局选择联体或组团")
            else:
                space = "联体"
        elif f.get("modularContinuous") and not text_field(f.get("moduleInterface")):
            issues.append("已标记模块化联体，需给出单元相接与拓展接口。")
        elif grouped:
            space = "组团"
        elif single:
            space = "单体"
    if not space:
        issues.append("需补地块内建筑和构筑物数量、相对占地，或模块接口、组团语义及主组织关系。")
    orientation = normalized_orientation(f.get("orientation"))
    if orientation not in rules["设计取向"] or not text_field(f.get("orientationBasis")):
        orientation = None
        issues.append("需提供设计取向及形制、现代结构或生态依据。")
    if orientation=="折衷／改造建筑" and not all(text_field(f.get(k)) for k in ("localLineage","modernIntervention")):
        orientation = None
        issues.append("折衷／改造建筑需同时说明地方原型和现代结构、材料或空间处理。")
    return dict(zip(BASE,(category,space,orientation))), issues


def entities(f):
    out = {}
    for e in f.get("entities",[]):
        demand(isinstance(e,dict) and all(text_field(e.get(k)) for k in ("id","name","kind","role")), "实体缺编号、名称、种类或主次")
        e=dict(e)
        if "orientation" in e:
            e["orientation"]=normalized_orientation(e["orientation"])
        kind = e["kind"]
        demand(e["id"] not in out and kind in BUILDING|STRUCTURE|LAND|{"建筑组团"}, "实体编号重复或种类未知")
        demand(e["role"] in ("主体","次要","点缀"), "实体主次未知")
        if "orientation" in e or "orientationBasis" in e:
            demand(e.get("orientation") in taxonomy()["设计取向"] and text_field(e.get("orientationBasis")),
                   "局部取向须同时指定取向与该实体的证据")
            if e["orientation"]!=normalized_orientation(f.get("orientation")):
                demand(e["role"]!="主体","局部取向只用于已命名的次要或点缀实体")
                if e["orientation"]=="折衷／改造建筑":
                    demand(text_field(e.get("localLineage")) and text_field(e.get("modernIntervention")),
                           "局部改造需在该实体说明地方原型及现代干预")
        if kind in BUILDING or kind=="建筑组团":
            demand(f.get("buildings")!=0,"零建筑地块不能绑定建筑部位")
        if kind=="建筑组团":
            if f.get("buildings") is not None and f.get("structures") is not None:
                demand(f["buildings"]+f["structures"]>=2,"组团至少有两个建筑或构筑单元")
        if kind in STRUCTURE:
            demand(f.get("structures")!=0,"零构筑物地块不能绑定构筑物")
        out[e["id"]] = e
    return out


def direction_applies(direction, orientation, entity):
    return orientation in direction["orientations"] and entity["kind"] in direction["applicableEntityKinds"]


def palette_for(pack):
    if pack is None:
        return read(DATA/"methods.json")
    return [{**p,"cityBasis":p["basis"]} for p in pack["methods"]]


def suggest(f):
    basic, issues = selection(f)
    parts = entities(f)
    city = next((p for p in city_packs() if p["city"]==f.get("city")),None)
    orientation = basic["设计取向"]
    origins = []
    if city and not issues:
        for t in city["terms"]:
            targets=[]
            for e in parts.values():
                effective=e.get("orientation",orientation)
                if direction_applies(t,effective,e):
                    targets.append(e["id"])
            if targets:
                origins.append({**t,"entities":targets})
    methods = []
    if not issues:
        for m in palette_for(city):
            targets = [e["id"] for e in parts.values() if e["kind"] in m["applicableEntityKinds"]]
            if targets:
                methods.append({"id":m["id"],"keyword":m["keyword"],"dimension":m["dimension"],"entities":targets,
                                "notes":m["notes"],"cityBasis":m.get("cityBasis")})
    return {"基础分类":basic,"待核":issues,"城市候选":origins,"手法候选":methods,"使用说明":"拣选方向可启动检索；选入制作须有实例证据。"}


def requests(f,key):
    val = f.get(key,[])
    demand(isinstance(val,list) and all(isinstance(i,dict) for i in val),f"{key} 需为数组")
    return val


def card(f):
    basic, issues = selection(f)
    demand(not issues," ".join(issues))
    demand(text_field(f.get("objectId")),"缺少地块或对象稳定编号")
    parts = entities(f)
    origins = requests(f,"prototypes")
    design = requests(f,"methods")
    if parts or origins or design:
        demand(any(p["role"]=="主体" for p in parts.values()),"先绑定至少一个实际主导主体")
    picked_city, picked_methods = [], []
    seen = set()
    pack = next((p for p in city_packs() if p["city"] == f.get("city")),None)
    demand(not origins or pack is not None,"该城市尚无原型词包")
    catalog = {t["id"]:t for t in (pack or {}).get("terms",[])}
    for q in origins:
        t = catalog.get(q.get("id"))
        e = parts.get(q.get("entity"))
        demand(t is not None and e is not None,"方向或控制实体不存在")
        effective=e.get("orientation",basic["设计取向"])
        demand(direction_applies(t,effective,e),"拣选方向与设计取向或实体不符")
        demand(text_field(q.get("basis")),"须提供方向与本次制作对象相关的依据")
        pair=(t["id"],e["id"])
        demand(pair not in seen,"重复的原型绑定")
        seen.add(pair)
        instance=q.get("instanceEvidence",{})
        required_text(instance, ("city","value","source","type","application","guidance","verification"))
        demand(instance["city"] == pack["city"], "实例证据的城市与制作地块不符")
        for field, expected in (("objectId",f["objectId"]),("entity",e["id"])):
            if field in instance:
                demand(instance[field] == expected, "证据归属不符 " + field)
        placeholders = {"尚未核实","暂无资料","待核","待核实","未知","待定"}
        direction_names = {d["keyword"] for d in catalog.values()}
        for field in ("value","source","type","verification"):
            demand(instance[field].strip() not in placeholders, "实例须提供可核实的具体内容 " + field)
        demand(instance["source"].strip() not in direction_names and instance["verification"].strip() not in direction_names, "需给出实例来源和核验内容")
        demand(instance["value"].strip() != t["keyword"] or instance["verification"].strip() != t["keyword"], "须说明本实例的具体特征")
        if t["origin"] == "条件方向":
            required_text(instance, ("regionalBasis","regionalSource"))
            demand(all(instance[k].strip() not in placeholders | direction_names for k in ("regionalBasis","regionalSource")),
                   "流派或方法需明确地方关联及其证据")
        for optional in ("period","lineage","destination"):
            if optional in instance:
                demand(text_field(instance[optional]) and instance[optional].strip() not in placeholders | direction_names,
                       "可选字段须有实例资料支持 " + optional)
        hierarchy={"city":pack["city"],"orientation":effective,"type":instance["type"]}
        if effective!=basic["设计取向"]:
            hierarchy["parcelOrientation"]=basic["设计取向"]
        hierarchy.update({k:instance[k] for k in ("period","lineage","destination") if k in instance})
        related = []
        if "referenceId" in q:
            demand(q["referenceId"] in t["referenceIds"], "城市参考与当前城市或方向不匹配")
            related = [ref for ref in pack["cityReferences"] if ref["id"] == q["referenceId"]]
            if related[0].get("applicableEntityKinds"):
                demand(e["kind"] in related[0]["applicableEntityKinds"], "城市参考与绑定实体种类不符")
        if not related and t.get("evidenceIds"):
            related = [ref for ref in pack["cityReferences"] if ref["id"] in t["evidenceIds"]]
        source_ids = {k for ref in related for k in ref["sourceIds"]}
        notes={"topicGroup":t["group"],"city_or_region":pack["city"],"region":pack["region"],"objectId":f["objectId"],"entity":e,
               "selection_basis":q["basis"],"catalogBasis":t["basis"],"catalogStatus":t["status"],
               "direction":t["keyword"],"directionOrigin":t["origin"],"value":instance["value"],
               "cityReferences":related,"sources":[s for s in pack["sources"] if s["id"] in source_ids],
               "instanceHierarchy":hierarchy,"instanceEvidence":dict(instance),
               "application":instance["application"],"guidance":instance["guidance"]}
        picked_city.append({"id":t["id"],"keyword":t["keyword"],"dimension":"城市特色","notes":notes})
    methods = {m["id"]:m for m in palette_for(pack)}
    conflicts = set()
    for q in design:
        m = methods.get(q.get("id"))
        e = parts.get(q.get("entity"))
        demand(m is not None and e is not None,"手法或实体不存在")
        n = dict(m["notes"])
        if "cityBasis" in m:
            n["methodSelectionBasis"]=m["cityBasis"]
        demand(e["kind"] in m["applicableEntityKinds"], f"{m['keyword']} 请绑定适用实体")
        demand(text_field(q.get("basis")),"手法需要本次设计意图及与其他已选特征兼容的依据")
        binding = (e["id"], m["id"])
        demand(binding not in conflicts, "重复的手法绑定")
        demand(not any((e["id"], other) in conflicts for other in m.get("conflictsWith", [])), "同一实体的设计手法互斥")
        conflicts.add(binding)
        if any(x["keyword"]==m["keyword"] and x["notes"]["entity"]["id"]==e["id"] for x in picked_city):
            raise ValueError("原型与设计手法重复")
        n.update(control_target=e["name"],target_kind=e["kind"],entity_id=e["id"],selection_basis=q["basis"])
        if "weight" in q:
            demand(q["weight"] in ("主体控制","次要控制","局部点缀"),"未知控制权重")
            demand(q["weight"]!="主体控制" or e["role"]=="主体","只有主导实体可设主体权重")
            n["control_weight"]=q["weight"]
        if e["role"]=="点缀":
            n["control_weight"]="局部点缀"
        elif e["role"]=="次要" and n["control_weight"]=="主体控制":
            n["control_weight"]="次要控制"
        picked_methods.append({"id":m["id"],"keyword":m["keyword"],"dimension":m["dimension"],"notes":n})
    evidence_keys=("orientation","role","roleBasis","buildings","structures","placeUse","largeFootprint","spaceBasis","moduleInterface",
                   "modularContinuous","groupRelation","primaryOrganization","orientationBasis","localLineage","modernIntervention")
    return {"schema":"urban-form-keywords/card/5","version":taxonomy()["version"],"catalogSha256":fingerprint(),"rulesSha256":rule_fingerprint(),
            "objectId":f["objectId"],"city":f.get("city"),**basic,"城市特色":picked_city,"设计补充":picked_methods,
            "entities":list(parts.values()),"classificationEvidence":{k:f[k] for k in evidence_keys if k in f},
            "reviewNotes":["已选手法超过五个，请核对每项的独立贡献。"] if len(picked_methods)>5 else []}


def display(c):
    result={k:c[k] for k in BASE}
    for k in ("城市特色","设计补充"):
        result[k]=list(dict.fromkeys(t["keyword"] for t in c[k]))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    for cmd in ("classify","suggest","card","display"):
        sub.add_parser(cmd).add_argument("input",type=Path)
    sub.add_parser("city").add_argument("name")
    sub.add_parser("read-city", help="原样读回已归档的城市包").add_argument("input", type=Path)
    sub.add_parser("build-city").add_argument("input",type=Path)
    sub.add_parser("methods").add_argument("city",nargs="?")
    sub.add_parser("taxonomy")
    q=sub.add_parser("search")
    q.add_argument("text")
    q.add_argument("--city")
    q.add_argument("--group",choices=("城市特色","设计补充","城市参考"))
    q.add_argument("--status",choices=("有城市参考","尚未核实","暂无资料","有据候选","拣选方向"))
    args=p.parse_args()
    try:
        read_rules(ROOT)
        if args.command=="build-city":
            result=build_city(read(args.input))
        elif args.command=="read-city":
            result = read(args.input)
            demand(isinstance(result, dict) and result.get("schema") in {f"urban-form-keywords/city/{n}" for n in range(1, 6)}, "未知的城市包格式")
            demand(text_field(result.get("city")) and isinstance(result.get("terms"), list), "城市包缺少城市或词项")
        elif args.command=="city":
            result=city_pack(args.name)
        elif args.command=="methods":
            result=palette_for(city_pack(args.city) if args.city else None)
        elif args.command=="taxonomy":
            result=taxonomy()
        elif args.command=="search":
            query=args.text.casefold()
            result=[]
            for pack in city_packs():
                if args.city and pack["city"]!=args.city:
                    continue
                for dimension, items in (("城市特色", pack["terms"]),("设计补充", palette_for(pack)),("城市参考", pack["cityReferences"])):
                    if args.group and dimension!=args.group:
                        continue
                    for item in items:
                        if args.status and item.get("status")!=args.status:
                            continue
                        searchable=[pack["city"],item["keyword"],item.get("direction",""),item.get("basis",""),
                                    item.get("dimension",""),item.get("cityBasis","")]
                        if query in " ".join(searchable).casefold():
                            row={"city":pack["city"],"group":dimension,**item}
                            if dimension in ("城市特色","城市参考"):
                                row["sources"]=[s for s in pack["sources"] if s["id"] in item["sourceIds"]]
                            result.append(row)
        else:
            f=read(args.input)
            demand(isinstance(f,dict),"输入应为一个制作对象")
            if args.command in ("card","display") and f.get("schema") in {f"urban-form-keywords/card/{v}" for v in (1,2,3,4,5)}:
                # Archived output retains its original taxonomy, evidence and fingerprints.
                result=f if args.command=="card" else display(f)
            elif args.command=="classify":
                b,i=selection(f)
                result={"基础分类":b,"待核":i}
            elif args.command=="suggest":
                result=suggest(f)
            else:
                c=card(f)
                result=c if args.command=="card" else display(c)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (OSError,ValueError,KeyError,TypeError) as exc:
        p.exit(2,str(exc)+"\n")


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
