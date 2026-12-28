from collections.abc import AsyncIterator

from openai import AsyncOpenAI

from app.core.config import settings


class LLMError(RuntimeError):
    pass


_client: AsyncOpenAI | None = None


def get_async_client() -> AsyncOpenAI:
    global _client
    if not settings.llm_ready:
        raise LLMError(
            "尚未配置大模型：请在 backend/.env 中填写 LLM_BASE_URL、LLM_API_KEY、LLM_MODEL"
        )
    if _client is None:
        _client = AsyncOpenAI(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            timeout=120,
            max_retries=1,
        )
    return _client


async def stream_chat(messages: list[dict]) -> AsyncIterator[str]:
    client = get_async_client()
    try:
        stream = await client.chat.completions.create(
            model=settings.llm_model,
            messages=messages,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
            stream=True,
        )
    except Exception as exc:  # noqa: BLE001
        raise LLMError(f"调用大模型失败：{exc}") from exc
    try:
        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            content = getattr(delta, "content", None)
            if content:
                yield content
    except Exception as exc:  # noqa: BLE001
        raise LLMError(f"读取大模型流式响应失败：{exc}") from exc


async def complete_chat(
    messages: list[dict],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> str:
    """非流式对话，返回完整文本。"""
    client = get_async_client()
    try:
        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=messages,
            temperature=settings.llm_temperature if temperature is None else temperature,
            max_tokens=settings.llm_max_tokens if max_tokens is None else max_tokens,
            stream=False,
        )
    except Exception as exc:  # noqa: BLE001
        raise LLMError(f"调用大模型失败：{exc}") from exc
    if not response.choices:
        return ""
    return (response.choices[0].message.content or "").strip()
