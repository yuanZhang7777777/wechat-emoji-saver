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
    root = ET.Element("xml")
    for tag, value in {
        "ToUserName": to_user,
        "FromUserName": from_user,
        "CreateTime": str(int(time.time())),
        "MsgType": "text",
        "Content": content,
    }.items():
        child = ET.SubElement(root, tag)
        child.text = value
    return ET.tostring(root, encoding="unicode", short_empty_elements=False)
