from functools import lru_cache
from typing import Any

from langchain_openai import ChatOpenAI

from .config import get_settings


class LLMUnavailableError(RuntimeError):
    """Raised when generation requires the remote model but it is unavailable."""


# 缓存清理函数
def clear_model_cache():
    """清除模型缓存，用于配置更新后重新加载"""
    get_chat_model.cache_clear()


@lru_cache(maxsize=8)
def get_chat_model(model_name: str | None = None):
    settings = get_settings()
    if not settings.llm_enabled or not settings.openai_api_key:
        return None
    kwargs: dict[str, Any] = {
        "model": model_name or settings.openai_model,
        "api_key": settings.openai_api_key,
        "temperature": 0.7,
        "timeout": settings.llm_timeout_seconds,
        "max_retries": settings.llm_max_retries,
    }
    if settings.openai_base_url:
        kwargs["base_url"] = settings.openai_base_url
    return ChatOpenAI(**kwargs)


def generate_with_llm(system: str, user: str, model_name: str | None = None) -> str:
    model = get_chat_model(model_name)
    if model is None:
        raise LLMUnavailableError("模型 API 未配置或未启用，已停止生成以避免发布本地兜底模板。")
    try:
        result = model.invoke([("system", system), ("user", user)])
    except Exception as exc:
        error_msg = str(exc)
        # 区分不同类型的错误
        if "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
            raise LLMUnavailableError(f"模型 API 调用超时：{exc}") from exc
        elif "auth" in error_msg.lower() or "key" in error_msg.lower() or "401" in error_msg:
            raise LLMUnavailableError(f"模型 API 认证失败：{exc}") from exc
        elif "rate" in error_msg.lower() or "429" in error_msg:
            raise LLMUnavailableError(f"模型 API 请求频率超限：{exc}") from exc
        else:
            raise LLMUnavailableError(f"模型 API 调用失败：{exc}") from exc
    text = str(getattr(result, "content", result)).strip()
    if not text:
        raise LLMUnavailableError("模型 API 返回空内容，已停止生成。")
    return text


def stream_with_llm(system: str, user: str, model_name: str | None = None):
    model = get_chat_model(model_name)
    if model is None:
        raise LLMUnavailableError("模型 API 未配置或未启用，已停止生成以避免发布本地兜底模板。")
    try:
        for chunk in model.stream([("system", system), ("user", user)]):
            content = getattr(chunk, "content", chunk)
            if isinstance(content, list):
                content = "".join(str(item.get("text", item)) if isinstance(item, dict) else str(item) for item in content)
            text = str(content)
            if text:
                yield text
    except Exception as exc:
        error_msg = str(exc)
        # 区分不同类型的错误
        if "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
            raise LLMUnavailableError(f"模型 API 流式调用超时：{exc}") from exc
        elif "auth" in error_msg.lower() or "key" in error_msg.lower() or "401" in error_msg:
            raise LLMUnavailableError(f"模型 API 认证失败：{exc}") from exc
        elif "rate" in error_msg.lower() or "429" in error_msg:
            raise LLMUnavailableError(f"模型 API 请求频率超限：{exc}") from exc
        else:
            raise LLMUnavailableError(f"模型 API 流式调用失败：{exc}") from exc
