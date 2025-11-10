"""应用配置模块

恢复被误删的 config.py。

用法:
from .config import get_settings
settings = get_settings()

settings.dascope_api_key  # 访问 Key
"""
from __future__ import annotations
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path
from dotenv import load_dotenv
import os

# 优先加载项目根目录下的 .env
_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
if _ENV_PATH.exists():
    load_dotenv(_ENV_PATH)  # 不抛错，若不存在直接跳过
else:
    # 也允许在 backend 目录下直接放置 .env
    _ALT = Path(__file__).resolve().parents[1] / ".env"
    if _ALT.exists():
        load_dotenv(_ALT)


class Settings(BaseSettings):
    """集中配置。

    字段支持通过环境变量覆盖：
    - DASHSCOPE_API_KEY
    - MODEL_NAME (默认 qwen-plus)
    - API_BASE (默认 dashscope OpenAI 兼容地址)
    - LOG_LEVEL (默认 info)
    """

    dascope_api_key: str | None = Field(default=None, alias="DASHSCOPE_API_KEY")
    model_name: str = Field(default="qwen-plus", alias="MODEL_NAME")
    api_base: str = Field(default="https://dashscope.aliyuncs.com/compatible-mode/v1", alias="API_BASE")
    log_level: str = Field(default="info", alias="LOG_LEVEL")
    database_url: str = Field(default="sqlite:///./finance.db", alias="DATABASE_URL")

    # 统一使用 Pydantic v2 的 SettingsConfigDict
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        protected_namespaces=("settings_",),
        env_file_encoding="utf-8",
    )

    @property
    def is_configured(self) -> bool:
        return bool(self.dascope_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """获取缓存的 Settings 实例。"""
    return Settings()  # type: ignore[arg-type]


def require_api_key() -> None:
    """若未配置 API Key 则抛出可读错误。"""
    if not get_settings().dascope_api_key:
        raise RuntimeError(
            "DASHSCOPE_API_KEY 未配置。请在项目根或 backend 目录下创建 .env 并写入: \n"
            "DASHSCOPE_API_KEY=你的真实Key\n"
        )


__all__ = ["get_settings", "require_api_key", "Settings"]
