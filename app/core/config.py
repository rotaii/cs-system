"""
智能客服系统 - 配置文件
"""
import os
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """系统配置"""

    # === 应用基础 ===
    APP_NAME: str = "智能客服系统"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # === LLM 配置 ===
    # 支持 OpenAI 兼容接口（OpenAI / DeepSeek / 通义千问 / 本地模型等）
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TEMPERATURE: float = 0.3
    LLM_MAX_TOKENS: int = 1024

    # === Embedding 配置 ===
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_BASE_URL: str = "https://api.openai.com/v1"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIM: int = 1536

    # === Redis ===
    REDIS_URL: str = "redis://localhost:6379/0"
    SESSION_TTL: int = 3600  # 会话过期时间（秒）

    # === 知识库 ===
    KNOWLEDGE_DIR: str = "knowledge"
    VECTOR_INDEX_PATH: str = "knowledge/faiss_index"
    TOP_K: int = 5  # 检索 top K 条
    SIMILARITY_THRESHOLD: float = 0.65  # 相似度阈值

    # === 微信公众号 ===
    WECHAT_TOKEN: str = ""
    WECHAT_ENCODING_AES_KEY: str = ""
    WECHAT_APP_ID: str = ""
    WECHAT_APP_SECRET: str = ""

    # === 企业微信 ===
    WECOM_CORP_ID: str = ""
    WECOM_AGENT_ID: str = ""
    WECOM_SECRET: str = ""
    WECOM_TOKEN: str = ""
    WECOM_ENCODING_AES_KEY: str = ""

    # === 转人工配置 ===
    HUMAN_TRANSFER_KEYWORDS: list = ["转人工", "人工客服", "人工服务", "找人工"]
    MAX_AUTO_TURNS: int = 10  # 自动回复最大轮次，超过建议转人工

    # === 日志 ===
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
