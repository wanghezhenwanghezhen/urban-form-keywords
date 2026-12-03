"""Render a single-file offline review of exactly this catalog."""
import argparse
import json
from pathlib import Path
from keywords import DATA, ROOT, card, city_pack, display, fingerprint, read, rule_fingerprint, taxonomy

def sample_cards():
    courtyard=next(t for t in city_pack("北京")["terms"] if t["keyword"]=="传统建筑类型")
    def courtyard_case(oid, name, relationship, source, evidence):
        return {"objectId":oid,"city":"北京","role":"居住生活","roleBasis":"按这所故居的原居住用途试读。",
                "buildings":4,"structures":0,"placeUse":"建筑用地","groupRelation":relationship,
                "spaceBasis":"制作卡示例将院内房屋简化为四个建模单元，实际工程需读总平面。",
                "orientation":"历史建筑","orientationBasis":"依据传统合院的居住空间组织。",
                "entities":[{"id":"home","name":name+"的院落房屋","kind":"建筑组团","role":"主体"}],
                "prototypes":[{"id":courtyard["id"],"entity":"home","basis":"北京市文物局资料记载此处四合院及其布局。",
                               "instanceEvidence":{"source":source,"city":"北京","value":"胡同四合院","verification":relationship,**evidence}}]}
    luxun=courtyard_case("case-luxun","北京鲁迅旧居","南北两组房屋与东西厢房共同面向院心。",
            "https://wwj.beijing.gov.cn/bjww/362771/362779/dlpqgzdwwbhdw/523397/index.html",
            {"type":"小型四合院","period":"1924年建","application":"四向房屋及其开间",
             "guidance":"按南、北各三间与东西厢房各两间组织院落。"})
    maodun=courtyard_case("case-maodun","茅盾故居","沿进深组织前后两进院落。",
            "https://wwj.beijing.gov.cn/bjww/362771/362772/545928/index.html",
            {"type":"两进四合院","application":"前后院的递进关系","guidance":"先确定两进院落的分界，再安排前后通行。"})
    field={"objectId":"demo-field","city":"苏州","role":"公共开放景观","roleBasis":"示例地块为公共运动场。",
           "buildings":0,"structures":0,"placeUse":"开放场地","orientation":"现代建筑","orientationBasis":"规划以现代运动场线和几何分区组织场地。",
           "entities":[{"id":"track","name":"田径场内场运动面","kind":"操场","role":"主体"}],"methods":[],"prototypes":[]}
    shop=read(ROOT/"references/example.json")
    # Show one concrete intervention from the Shanghai palette on an actual facade entity.
    dictionary={m["id"]:m for m in read(DATA/"methods.json")}
    method=next((dictionary[p["id"]] for p in city_pack("上海")["methods"]
                 if dictionary[p["id"]]["notes"]["control_target"]=="建筑立面"),None)
    if method:
        shop["entities"][1]["name"]="书店西侧临街立面"
        shop["methods"]=[{"id":method["id"],"entity":"west","basis":"示例立面详图将"+method["keyword"]+"限定在西侧临街面，其他立面保留。"}]
    examples=[("北京鲁迅旧居 · 小型四合院",luxun),("茅盾故居 · 两进四合院",maodun),
              ("上海书店 · 局部手法",shop),("苏州运动场 · 补充留空",field)]
    for city,name,value,url,description,guidance in (
        ("北京","颐和园","皇家山水园林","https://whc.unesco.org/en/list/880/",
         "遗产说明以万寿山、昆明湖组织皇家园林。","先安排山体与开阔湖面，再联系滨水建筑。"),
        ("苏州","沧浪亭","城市私家山水园林","https://whc.unesco.org/en/list/813/",
         "遗产说明将沧浪亭列入苏州古典山水园林，并指出私家园林以有限宅地摹写自然。","先在宅园范围组织水、石与植被，再确定建筑观景位置。")):
        entity={"id":"garden","name":name+"园林整体","kind":"景观整体","role":"主体"}
        evidence={"city":city,"value":value,"type":value,"source":url,"verification":description,
                  "application":entity["name"],"guidance":guidance}
        facts={"objectId":"garden-"+city,"city":city,"role":"公共开放景观","roleBasis":"示例聚焦园林空间。",
               "placeUse":"公园","structures":1,"spaceBasis":"示例以园中确有构筑物判定公园。数量为建模抽样。",
               "orientation":"景观","orientationBasis":description,"entities":[entity],
               "prototypes":[{"id":"urban-landscape","entity":"garden","basis":description,"instanceEvidence":evidence}]}
        examples.append((city+name+" · 城市景观",facts))
    result=[]
    for title,facts in examples:
        full=card(facts)
        result.append({"name":title,"display":display(full),"card":full})
    return result

def render(path, history=None):
    rule_fingerprint()
    data={"taxonomy":taxonomy(),"methods":read(DATA/"methods.json"),"cities":read(DATA/"cities.json"),
          "hash":fingerprint(),"rules":rule_fingerprint(),"coverage":read(DATA/"coverage.json"),
          "history":history,"samples":sample_cards()}
    raw=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    template=(ROOT/"references/review.html").read_text(encoding="utf-8")
    path.write_bytes(template.replace("<!--CATALOG-->",raw).encode("utf-8"))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--history",type=Path)
    a=p.parse_args()
    render(a.output,read(a.history) if a.history else None)
