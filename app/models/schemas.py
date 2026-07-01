"""
Pydantic 数据模型
"""
from pydantic import BaseModel, Field
from typing import Optional


class ChatRequest(BaseModel):
    """聊天请求"""
    user_id: str = Field(..., description="用户唯一标识")
    message: str = Field(..., min_length=1, max_length=2000, description="用户消息")
    channel: str = Field(default="web", description="渠道: web/wechat/wecom")


class ChatResponse(BaseModel):
    """聊天响应"""
    reply: str
    session_id: str
    turn_count: int
    from_knowledge: bool = False
    suggest_handoff: bool = False


class FAQItem(BaseModel):
    """FAQ 条目"""
    question: str = Field(..., description="问题")
    answer: str = Field(..., description="标准回答")
    category: str = Field(default="通用", description="分类")


class FAQBatchImport(BaseModel):
    """批量导入 FAQ"""
    items: list[FAQItem]


class FAQSearchRequest(BaseModel):
    """知识库检索请求"""
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


class SystemStatus(BaseModel):
    """系统状态"""
    status: str = "running"
    knowledge_base_size: int = 0
    active_sessions: int = 0
    version: str = "1.0.0"
