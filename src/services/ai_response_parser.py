"""
AI 响应解析工具
"""
import json
import re
from typing import Any


class EmptyAIResponseError(ValueError):
    """AI 返回了空内容。"""


class TruncatedAIResponseError(ValueError):
    """AI 的回答达到输出上限。"""


class InvalidAnalysisFormatError(ValueError):
    """AI returned JSON that does not match the product-analysis contract."""


def analysis_error_code(error: Exception) -> str:
    """Stable, non-sensitive code for an analysis failure."""
    if isinstance(error, TruncatedAIResponseError):
        return "incomplete"
    if isinstance(error, json.JSONDecodeError):
        return "incomplete" if error.msg.lower().startswith("unterminated string") else "format"
    if isinstance(error, InvalidAnalysisFormatError):
        return "format"
    if isinstance(error, EmptyAIResponseError):
        return "empty"
    if isinstance(error, TimeoutError) or type(error).__name__ in {"APITimeoutError", "ReadTimeout"}:
        return "timeout"
    return "unavailable"


_THINK_BLOCK = re.compile(r"<(?:think|thinking)>.*?</(?:think|thinking)>", re.I | re.S)
_THINK_START = re.compile(r"<(?:think|thinking)>", re.I)


def extract_ai_response_content(response: Any, *, allow_reasoning: bool = True) -> str:
    """从不同形态的 AI 响应中提取文本内容。"""
    if response is None:
        raise EmptyAIResponseError("AI响应对象为空。")

    if isinstance(response, (bytes, bytearray)):
        text = response.decode("utf-8", errors="replace")
        return _normalize_text_content(text)

    if isinstance(response, str):
        return _normalize_text_content(response)

    if getattr(response, "status", None) == "incomplete":
        reason = getattr(getattr(response, "incomplete_details", None), "reason", None)
        if reason == "max_output_tokens":
            raise TruncatedAIResponseError("AI 输出达到 token 上限，结果不完整。")
        raise EmptyAIResponseError("AI 未完成回答。")

    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str):
        return _normalize_text_content(output_text)

    choices = getattr(response, "choices", None)
    if choices:
        if getattr(choices[0], "finish_reason", None) == "length":
            raise TruncatedAIResponseError("AI 输出达到 token 上限，结果不完整。")
        message = getattr(choices[0], "message", None)
        if message is None:
            raise EmptyAIResponseError("AI响应缺少 message。")
        content = getattr(message, "content", None)
        
        # 智谱等 OpenAI 兼容网关在某些模式下会把输出放在 reasoning_content 而非 content
        try:
            return _normalize_text_content(_coerce_content_parts(content))
        except EmptyAIResponseError:
            reasoning_content = getattr(message, "reasoning_content", None)
            if allow_reasoning and reasoning_content:
                return _normalize_text_content(_coerce_content_parts(reasoning_content))
            raise

    raise ValueError(f"无法识别的AI响应类型: {type(response).__name__}")


def parse_ai_response_json(content: str) -> dict:
    """解析 AI 文本响应中的 JSON。"""
    content = _THINK_BLOCK.sub("", content)
    if _THINK_START.search(content):
        raise TruncatedAIResponseError("AI 推理块未结束，没有完整的分析结果。")
    cleaned = _strip_code_fences(content)
    match = re.search(r"[{\[]", cleaned)
    if not match:
        raise json.JSONDecodeError("AI 响应没有 JSON 对象", cleaned, 0)
    # 只解码第一个顶层值；顶层损坏时不把内部子对象误当成结果。
    parsed, _ = json.JSONDecoder().raw_decode(cleaned, match.start())
    if not isinstance(parsed, dict):
        raise json.JSONDecodeError("AI 分析需要顶层 JSON 对象", cleaned, match.start())
    return parsed


def _coerce_content_parts(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, (bytes, bytearray)):
        return content.decode("utf-8", errors="replace")
    if not isinstance(content, list):
        raise ValueError(f"AI响应内容类型不受支持: {type(content).__name__}")

    parts: list[str] = []
    for item in content:
        if isinstance(item, str):
            parts.append(item)
            continue
        if isinstance(item, dict):
            text = item.get("text")
            if isinstance(text, str):
                parts.append(text)
            continue
        text = getattr(item, "text", None)
        if isinstance(text, str):
            parts.append(text)
    return "".join(parts)


def _normalize_text_content(content: str) -> str:
    text = str(content).strip()
    if not text:
        raise EmptyAIResponseError("AI响应内容为空。")
    return text


def _strip_code_fences(content: str) -> str:
    cleaned = content.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    if cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    return cleaned.strip()
