from __future__ import annotations
from openai import OpenAI
from ..config import get_settings

_settings = get_settings()

_client: OpenAI | None = None

def get_qwen_client() -> OpenAI:
    global _client
    if _client is None:
        if not _settings.dascope_api_key:
            raise RuntimeError("DASHSCOPE_API_KEY 未配置，请在 .env 中设置")
        _client = OpenAI(
            api_key=_settings.dascope_api_key,
            base_url=_settings.api_base,
        )
    return _client

async def chat_completion(messages: list[dict], temperature: float = 0.3, max_tokens: int = 1024):
    client = get_qwen_client()
    resp = client.chat.completions.create(
        model=_settings.model_name,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content if resp.choices else ""

def chat_completion_sync(messages: list[dict], temperature: float = 0.3, max_tokens: int = 1024):
    client = get_qwen_client()
    resp = client.chat.completions.create(
        model=_settings.model_name,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content if resp.choices else ""
