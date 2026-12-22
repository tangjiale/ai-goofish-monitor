"""Normalize AI evidence without treating missing or fabricated citations as facts."""
from __future__ import annotations

from unicodedata import normalize

MAX_CHECKS = 12
TEXT_FIELDS = {
    "title": "商品标题",
    "description": "商品描述",
    "price": "当前售价",
}


def _text(value: object, limit: int = 140) -> str:
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def _match_text(value: str) -> str:
    return normalize("NFKC", value).casefold()


def normalize_hard_checks(raw: object, record: dict, *, image_count: int) -> list[dict]:
    if not isinstance(raw, list):
        return []

    product = record.get("商品信息")
    product = product if isinstance(product, dict) else {}
    seller = record.get("卖家信息")
    seller = seller if isinstance(seller, dict) else {}
    checks: dict[str, dict] = {}
    for entry in raw[: 3 * MAX_CHECKS]:
        if not isinstance(entry, dict):
            continue
        label = _text(entry.get("condition"), 72)
        if not label:
            continue
        key = _match_text(label)
        if key not in checks and len(checks) >= MAX_CHECKS:
            continue

        status = entry.get("status")
        source = entry.get("source")
        evidence = _text(entry.get("evidence"))
        note = _text(entry.get("note"))
        image_index = entry.get("image_index")
        verified = False
        if status in ("met", "unmet") and evidence and len(evidence) >= 2:
            if isinstance(source, str) and source in TEXT_FIELDS:
                observed = _text(product.get(TEXT_FIELDS[source]), 6000)
                verified = _match_text(evidence) in _match_text(observed)
            elif source == "seller_credit":
                observed = _text(seller.get("卖家信用等级"))
                # Credit labels overlap ("极好" vs "好"), so require the exact
                # full platform label; missing/unknown credit is not evidence.
                verified = (
                    bool(observed)
                    and observed not in {"暂无", "未知", "无", "-", "N/A"}
                    and _match_text(evidence) == _match_text(observed)
                )
            elif source == "image":
                verified = type(image_index) is int and 1 <= image_index <= image_count

        if verified:
            check = {"condition": label, "status": status, "source": source, "evidence": evidence}
            if source == "image":
                check["image_index"] = image_index
        else:
            # Never show an unverifiable claim as the reason for passing or failing.
            check = {"condition": label, "status": "unknown", "source": "none"}
            if note and status == "unknown":
                check["note"] = note
        if key in checks and checks[key]["status"] != check["status"]:
            checks[key] = {"condition": label, "status": "unknown", "source": "none"}
        elif key not in checks:
            checks[key] = check
    return list(checks.values())
