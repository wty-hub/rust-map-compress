# 极限压缩《铁锈战争》的地图
# 适用于铁锈战争 1.15
# author: wty-hub

from collections import defaultdict
from dataclasses import dataclass
from itertools import product
import string
from lxml import etree
import argparse

parser_arg = argparse.ArgumentParser(description="极限压缩《铁锈战争》的地图")
parser_arg.add_argument(
    "--origin-map",
    type=str,
    help="原始地图文件",
)
parser_arg.add_argument(
    "--export-map",
    type=str,
    help="输出压缩后的地图文件",
    help="输出压缩后的地图文件",
)
parser_arg.usage = (
    "python 压缩地图.py --origin-map <原始地图文件> --export-map <输出压缩后的地图文件>\n"
    "例如: python 压缩地图.py --origin-map 原始地图.xml --export-map 压缩后地图.xml"
)
args = parser_arg.parse_args()


parser = etree.XMLParser(remove_blank_text=True)

tree = etree.parse(args.origin_map, parser)

root = tree.getroot()


image_nodes = root.xpath("/map/tileset/image")
print(f"delete {len(image_nodes)} image nodes")
for n in image_nodes:
    p = n.getparent()
    p.remove(n)

tilesets = root.xpath("/map/tileset")
tileset_name_del_cnt = 0
for s in tilesets:
    if "name" in s.attrib:
        del s.attrib["name"]
        tileset_name_del_cnt += 1
print(f"delete {tileset_name_del_cnt} tileset names")


other_objectgroups = root.xpath(
    '/map/objectgroup[@name != "Triggers" and @name != "UnitObjects"]'
)
objectgroup_del_cnt = 0
for g in other_objectgroups:
    p = g.getparent()
    p.remove(g)
    objectgroup_del_cnt += 1
print(f"delete {objectgroup_del_cnt} objectgroups")


def gen_minimal_strings(n):
    chars = string.ascii_lowercase + string.digits
    result = []
    length = 1
    while len(result) < n:
        for p in product(chars, repeat=length):
            result.append("".join(p))
            if len(result) == n:
                break
        length += 1
    return result


keep_names = {"units", "items", "set", "ground"}

layers = root.xpath("/map/layer")
for layer in layers:
    # 获取 name 属性，如果没有则默认为空字符串
    name = layer.attrib.get("name", "")

    # 将其转为小写进行比对
    if name.lower() not in keep_names:
        parent = layer.getparent()
        if parent is not None:
            print(f"remove layer {name}")
            parent.remove(layer)


unitobject_layers = root.xpath('/map/objectgroup[@name = "UnitObjects"]')
if unitobject_layers:
    unitobject_name_del_cnt = 0
    unitobject_layer = unitobject_layers[0]
    unitobjects = unitobject_layer.xpath("./object")
    for o in unitobjects:
        if "name" in o.attrib:
            del o.attrib["name"]
            unitobject_name_del_cnt += 1

    print(f"delete {unitobject_name_del_cnt} unitobject names")


trigger_references = defaultdict(int)
trigger_substitudes = {}

reference_properties = [
    "activatedBy",
    "deactivatedBy",
    "target",
    "alsoActivate",
    "whenActivatedIds",
]
condition = " or ".join(f'@name="{p}"' for p in reference_properties)
print(condition)

unitobject_layers = root.xpath('/map/objectgroup[@name = "Triggers"]')
if unitobject_layers:
    name_count = 0
    id_count = 0
    trigger_layer = unitobject_layers[0]
    trigger_objects = trigger_layer.xpath("./object")
    minimal_names = gen_minimal_strings(len(trigger_objects))
    for o in trigger_objects:
        if "name" in o.attrib and o.attrib["name"] != "map_info":
            trigger_references[o.attrib["name"]] = 0
            name_count += 1
        id_objects = o.xpath('./properties/property[@name = "id"]')
        if id_objects:
            for id_object in id_objects:
                trigger_references[id_object.attrib["value"]] = 0
                id_count += 1

    # print(trigger_references)
    print(f"name_count: {name_count}, id_count: {id_count}")

    ref_count = 0
    for o in trigger_objects:

        ref_properties = o.xpath(f"./properties/property[{condition}]")

        if ref_properties:
            for p in ref_properties:
                trigger_references[p.attrib["value"]] += 1
                ref_count += 1
    print("ref count:", ref_count)

    sorted_trigger_references = list(
        filter(
            lambda x: x[1] != 0,
            sorted(trigger_references.items(), key=lambda item: item[1], reverse=True),
        )
    )
    minimal_names = gen_minimal_strings(len(sorted_trigger_references))
    for (k, v), min_name in zip(sorted_trigger_references, minimal_names):
        trigger_substitudes[k] = min_name

    substitude_cnt = 0
    del_cnt = 0
    for o in trigger_objects:
        if "name" in o.attrib and o.attrib["name"] != "map_info":
            if o.attrib["name"] in trigger_substitudes:
                o.attrib["name"] = trigger_substitudes[o.attrib["name"]]
                substitude_cnt += 1
            else:
                del o.attrib["name"]
                del_cnt += 1

        id_objects = o.xpath('./properties/property[@name = "id"]')
        if id_objects:
            for id_object in id_objects:
                if id_object.attrib["value"] in trigger_substitudes:
                    id_object.attrib["value"] = trigger_substitudes[
                        id_object.attrib["value"]
                    ]
                    substitude_cnt += 1
                else:
                    id_object.getparent().remove(id_object)
                    del_cnt += 1

        ref_properties = o.xpath(f"./properties/property[{condition}]")

        if ref_properties:
            for p in ref_properties:
                p.attrib["value"] = trigger_substitudes[p.attrib["value"]]
                substitude_cnt += 1

    print(f"substitude count: {substitude_cnt}, del count: {del_cnt}")


compact_xml = etree.tostring(tree, encoding="utf-8", xml_declaration=True)
tree.write(args.export_map, encoding="utf-8")
