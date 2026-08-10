from __future__ import annotations

import xml.etree.ElementTree as ET


def parse_wechat_xml(body: bytes) -> dict[str, str]:
    root = ET.fromstring(body)
    result: dict[str, str] = {}
    for child in root:
        result[child.tag] = child.text or ""
    return result
