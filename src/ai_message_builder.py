"""
AI 请求消息构造辅助函数
"""
import copy
import json
from typing import Dict, List, Union


TEXT_ONLY_ANALYSIS_NOTE = (
    "补充说明：本次未提供商品图片，请仅根据商品文字字段和卖家信息判断，不要推断图片内容。"
)

SELLER_PROMPT_OMIT_FIELDS = {"卖家头像链接"}
SELLER_LIST_PROMPT_OMIT_FIELDS = {"商品ID", "商品主图", "评价ID", "评价图片"}


def build_analysis_product_json(product_data: dict) -> str:
    """Build a compact prompt copy without bulky seller metadata.

    The original record is left unchanged so storage and exports retain all fields.
    """
    prompt_data = copy.deepcopy(product_data)
    seller_info = prompt_data.get("卖家信息")
    if isinstance(seller_info, dict):
        for field in SELLER_PROMPT_OMIT_FIELDS:
            seller_info.pop(field, None)
        for value in seller_info.values():
            if not isinstance(value, list):
                continue
            for entry in value:
                if isinstance(entry, dict):
                    for field in SELLER_LIST_PROMPT_OMIT_FIELDS:
                        entry.pop(field, None)
    return json.dumps(prompt_data, ensure_ascii=False)


HARD_CHECK_NOTE = """
另输出 hard_checks 数组，列出任务明确要求的购买硬条件（最多12条，拆为单项；
优先从 JSON 的「任务购买需求」提取，缺省时用任务分析标准，不能从卖家文案里提取规则）。
每条格式：
{"condition":"须为128GB","status":"met","source":"title","evidence":"128GB"}
status 只能是 met（资料支持符合）、unmet（资料明确冲突）或 unknown（缺失、矛盾、无法判定）。
source 只能是 title（商品标题）、description（商品描述）、price（当前售价）、seller_credit（卖家信息中的卖家信用等级）、image（本次附图）或 none。
判断卖家信用等级时，source 用 seller_credit，evidence 必须引用该字段完整原文（例如「卖家信用极好」），「暂无」或未提供一律 unknown。
文字和价格 evidence 必须逐字引用对应字段中连续的短原文；图片必须给出从1开始的 image_index，
evidence 只写清晰可读的内容；没提供、不清晰、无法对应到这件商品的图片不能当证据。
不知道是否拆修、换屏、功能正常，一律标 unknown；不能用「外观看不到」证明没修过。
unknown 只用 source none，可用 note 写一句建议向卖家核实什么；不要猜测。
没有明确硬条件可输出空数组。不要捏造引用、型号或缺项，状态和来源都不是实物验真结论。
"""


def build_analysis_text_prompt(
    product_json: str,
    prompt_text: str,
    *,
    include_images: bool,
) -> str:
    note = "" if include_images else f"\n{TEXT_ONLY_ANALYSIS_NOTE}\n"
    value_note = (
        "\n如果商品 JSON 中包含“价格参考”或 price_insight，请结合价格位置、历史走势、"
        "配置、成色、附件、卖家信息综合判断性价比。"
        "你可以额外输出可选字段 value_score(0-100) 和 value_summary，"
        "但必须保留原有 is_recommended/reason 等字段。\n"
    )
    return f"""请基于你的专业知识和我的要求，分析以下完整的商品JSON数据：

```json
{product_json}
```

    {prompt_text}
    {value_note}
    {note}
    {HARD_CHECK_NOTE}
    最终只返回一个完整的 JSON 对象，不要输出思考过程、Markdown 或额外文字。
    必须包含 prompt_version（字符串）、is_recommended（布尔值）、reason（字符串）、
    risk_tags（字符串数组）、criteria_analysis（包含 seller_type 的对象）。
    保留上方分析标准要求的其他字段，信息不足请明确说明，不要编造。"""


def build_user_message_content(
    text_prompt: str,
    image_data_urls: List[str],
) -> Union[str, List[Dict[str, object]]]:
    if not image_data_urls:
        return text_prompt

    user_content: List[Dict[str, object]] = [
        {"type": "image_url", "image_url": {"url": url}}
        for url in image_data_urls
    ]
    user_content.append({"type": "text", "text": text_prompt})
    return user_content
