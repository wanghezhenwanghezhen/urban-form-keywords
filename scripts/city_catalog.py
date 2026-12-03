"""Compile a city palette, preserving the evidence level of each short term."""
import hashlib
from urllib.parse import urlsplit

STATUS = ("有据候选", "拣选方向")
REVISION_SHA256 = "8127d3cd99c51d1daee32bea3884c0904abb3f344ee281b52c435f1b337dcece"
ORIGINAL_SHA256 = "3f56e6b8b64646661bcd283bb8be33e96f332a90d671bc14f9c8450e728e72f2"


def required_text(record, names):
    if not isinstance(record, dict) or any(
        not isinstance(record.get(k), str) or not record[k].strip() for k in names
    ):
        raise ValueError("缺少文本字段 " + " / ".join(names))


def read_rules(root):
    original = (root / "references/原始规则.md").read_bytes()
    if hashlib.sha256(original).hexdigest() != ORIGINAL_SHA256:
        raise ValueError("内部原始规则指纹不符，请核对原件")
    original.decode("utf-8-sig")
    revised = (root / "references/当前修订.md").read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(revised).hexdigest() != REVISION_SHA256:
        raise ValueError("当前修订指纹不符，请核对此版规则")
    current = revised.decode("utf8")
    if not all(s in current for s in ("§2.3", "§2.4", "20", "实例")):
        raise ValueError("当前修订缺少拣选或组卡约定")
    return current


def unique_list(rows, prop, size=None):
    if not isinstance(rows, list) or (size is not None and len(rows) != size):
        raise ValueError(f"{prop} 列表应有 {size} 项" if size is not None else f"{prop} 需为列表")
    for row in rows:
        required_text(row, [prop])
    if len({r[prop].strip().casefold() for r in rows}) != len(rows):
        raise ValueError("重复的 " + prop)
    return {r[prop]: r for r in rows}


def compile_pack(draft, methods, version, rules, directions):
    required_text(draft, ("city", "region", "group"))
    sources = unique_list(draft.get("sources", []), "id")
    for source in sources.values():
        required_text(source, ("title", "url"))
        address = urlsplit(source["url"])
        if address.scheme not in ("http", "https") or not address.hostname:
            raise ValueError("城市来源需要可复查的网页链接")
    # Common options and editorially verified local topics have independent origins.
    topics = draft.get("cityTopics", [])
    unique_list(topics, "id")
    for topic in topics:
        required_text(topic, ("keyword","basis","group","origin"))
        if topic["group"] not in ("历史建筑","功能建筑") or topic.get("orientations") != [topic["group"]]:
            raise ValueError("城市主题取向无效")
        if not topic.get("applicableEntityKinds") or not topic.get("evidenceIds"):
            raise ValueError("逐城主题须限定实体并引用本城资料")
    definitions = unique_list([*directions, *topics], "id")
    order = {k:i for i,k in enumerate(("历史建筑","折衷／改造建筑","现代建筑","景观","功能建筑"))}
    definitions = dict(sorted(definitions.items(), key=lambda row: order[row[1]["group"]]))
    unique_list(list(definitions.values()), "keyword", 20)
    if set(d["group"] for d in definitions.values()) != set(order) or not any(t["group"]=="历史建筑" for t in topics):
        raise ValueError("五组必须齐备，历史与功能各有逐城来源")
    references = {key:{"sourceIds":[], "directionIds":[], **ref}
                  for key, ref in unique_list(draft.get("cityReferences", []), "id").items()}
    by_direction = {key: [] for key in definitions}
    for ref in references.values():
        required_text(ref, ("keyword", "basis", "status"))
        if ref["status"] not in STATUS:
            raise ValueError("城市参考状态无效")
        for field, choices in (("sourceIds", sources), ("directionIds", definitions)):
            values = ref.get(field, [])
            if not isinstance(values, list) or len(set(values)) != len(values) or any(k not in choices for k in values):
                raise ValueError("城市参考的引用无效 " + field)
        if ref["status"] == "有据候选" and not ref.get("sourceIds"):
            raise ValueError("有据的城市参考需要来源")
        for key in ref.get("directionIds", []):
            if definitions[key]["origin"]=="条件方向" and ref["status"]=="有据候选":
                required_text(ref, ("regionalBasis",))
            by_direction[key].append(ref)
    for topic in topics:
        for rid in topic["evidenceIds"]:
            ref=references.get(rid)
            if not ref or ref["status"]!="有据候选" or not ref["sourceIds"]:
                raise ValueError("本城主题证据未核 " + rid)
            if ref not in by_direction[topic["id"]]:
                by_direction[topic["id"]].append(ref)
    terms = []
    for key, definition in definitions.items():
        refs = by_direction[key]
        status = "暂无资料"
        if refs:
            status = "有城市参考" if any(r["status"] == "有据候选" for r in refs) else "尚未核实"
        terms.append({**definition, "status":status, "referenceIds":[r["id"] for r in refs],
                      "sourceIds":list(dict.fromkeys(k for r in refs for k in r.get("sourceIds", [])))})
    if "terms" in draft and draft["terms"] != terms:
        raise ValueError("方向选项由共用目录及本城参考生成；请更新 cityReferences 后重新编制")
    dictionary = unique_list(methods, "id", 31)
    unique_list(methods, "keyword", 31)
    supplied = draft.get("methods")
    if supplied is not None and (not isinstance(supplied,list) or [r.get("id") for r in supplied] != list(dictionary)):
        raise ValueError("设计补充必须按共用预制的原顺序提供全部31项")
    expanded = [{**m,"basis":"全城共用设计手法；按本次任务和指定实体取用。"} for m in methods]
    return {"schema":"urban-form-keywords/city/5","version":version,"rulesSha256":rules,
            "city":draft["city"],"region":draft["region"],"group":draft["group"],
            "sources":list(sources.values()),"cityReferences":list(references.values()),
            "cityTopics":topics,"terms":terms,"methods":expanded}
