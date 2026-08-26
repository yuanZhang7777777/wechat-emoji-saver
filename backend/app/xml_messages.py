from __future__ import annotations

import time
import xml.etree.ElementTree as ET


def parse_wechat_xml(body: bytes) -> dict[str, str]:
    root = ET.fromstring(body)
    result: dict[str, str] = {}
    for child in root:
        result[child.tag] = child.text or ""
    return result


def build_text_reply(to_user: str, from_user: str, content: str) -> str:
    return _build_reply(to_user, from_user, "text", {"Content": content})


def build_image_reply(to_user: str, from_user: str, media_id: str) -> str:
    return _build_reply(to_user, from_user, "image", {"Image": {"MediaId": media_id}})


def _build_reply(to_user: str, from_user: str, msg_type: str, payload: dict[str, str | dict[str, str]]) -> str:
    root = ET.Element("xml")
    for tag, value in {
        "ToUserName": to_user,
        "FromUserName": from_user,
        "CreateTime": str(int(time.time())),
    }.items():
        child = ET.SubElement(root, tag)
        child.text = value
    msg_type_node = ET.SubElement(root, "MsgType")
    msg_type_node.text = msg_type
    for tag, value in payload.items():
        child = ET.SubElement(root, tag)
        if isinstance(value, dict):
            for sub_tag, sub_value in value.items():
                sub_child = ET.SubElement(child, sub_tag)
                sub_child.text = sub_value
        else:
            child.text = value
    return ET.tostring(root, encoding="unicode", short_empty_elements=False)
