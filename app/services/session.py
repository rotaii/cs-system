"""
会话管理 - 多轮对话上下文
使用 Redis 存储会话状态
"""
import json
import time
import uuid
from typing import Optional
from dataclasses import dataclass, field, asdict
import redis.asyncio as aioredis
from app.core.config import settings
from app.core.logger import log


@dataclass
class Message:
    role: str  # user / assistant / system
    content: str
    timestamp: float = field(default_factory=time.time)
    metadata: dict = field(default_factory=dict)


@dataclass
class Session:
    session_id: str
    user_id: str
    channel: str  # web / wechat / wecom
    messages: list[dict] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    turn_count: int = 0
    is_human_handoff: bool = False
    metadata: dict = field(default_factory=dict)


class SessionManager:
    """会话管理器"""

    def __init__(self):
        self._redis: Optional[aioredis.Redis] = None

    async def init(self):
        """初始化 Redis 连接"""
        try:
            self._redis = aioredis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                max_connections=20,
            )
            await self._redis.ping()
            log.info(f"Redis 连接成功: {settings.REDIS_URL}")
        except Exception as e:
            log.warning(f"Redis 连接失败，使用内存模式: {e}")
            self._redis = None
            self._memory_store: dict[str, dict] = {}

    def _session_key(self, session_id: str) -> str:
        return f"cs:session:{session_id}"

    def _user_session_key(self, user_id: str, channel: str) -> str:
        return f"cs:user:{channel}:{user_id}"

    async def get_or_create_session(
        self, user_id: str, channel: str = "web"
    ) -> Session:
        """获取或创建会话"""
        # 查找用户当前会话
        existing_id = await self._get_user_session_id(user_id, channel)
        if existing_id:
            session = await self.get_session(existing_id)
            if session and not session.is_human_handoff:
                return session

        # 创建新会话
        session_id = str(uuid.uuid4())[:12]
        session = Session(
            session_id=session_id,
            user_id=user_id,
            channel=channel,
        )

        # 添加系统提示
        system_msg = Message(
            role="system",
            content=self._get_system_prompt(),
        )
        session.messages.append(asdict(system_msg))

        await self._save_session(session)
        await self._set_user_session_id(user_id, channel, session_id)

        log.info(f"新建会话: {session_id} | 用户: {user_id} | 渠道: {channel}")
        return session

    async def get_session(self, session_id: str) -> Optional[Session]:
        """获取会话"""
        if self._redis:
            data = await self._redis.get(self._session_key(session_id))
            if data:
                d = json.loads(data)
                return Session(**d)
        else:
            data = self._memory_store.get(session_id)
            if data:
                return Session(**data)
        return None

    async def add_message(self, session_id: str, role: str, content: str, metadata: dict = None):
        """添加消息到会话"""
        session = await self.get_session(session_id)
        if not session:
            return

        msg = Message(role=role, content=content, metadata=metadata or {})
        session.messages.append(asdict(msg))

        if role == "user":
            session.turn_count += 1

        await self._save_session(session)

    async def get_history(self, session_id: str, limit: int = 20) -> list[dict]:
        """获取对话历史"""
        session = await self.get_session(session_id)
        if not session:
            return []
        # 保留系统提示 + 最近 N 条
        messages = session.messages
        if len(messages) > limit + 1:
            messages = [messages[0]] + messages[-(limit):]
        return messages

    async def request_human_handoff(self, session_id: str):
        """请求转人工"""
        session = await self.get_session(session_id)
        if session:
            session.is_human_handoff = True
            await self._save_session(session)

    async def end_session(self, session_id: str):
        """结束会话"""
        if self._redis:
            await self._redis.delete(self._session_key(session_id))
        else:
            self._memory_store.pop(session_id, None)

    async def _save_session(self, session: Session):
        """保存会话"""
        data = json.dumps(asdict(session), ensure_ascii=False)
        if self._redis:
            await self._redis.set(
                self._session_key(session.session_id),
                data,
                ex=settings.SESSION_TTL,
            )
        else:
            self._memory_store[session.session_id] = asdict(session)

    async def _get_user_session_id(self, user_id: str, channel: str) -> Optional[str]:
        if self._redis:
            return await self._redis.get(self._user_session_key(user_id, channel))
        return None

    async def _set_user_session_id(self, user_id: str, channel: str, session_id: str):
        if self._redis:
            await self._redis.set(
                self._user_session_key(user_id, channel),
                session_id,
                ex=settings.SESSION_TTL,
            )

    def _get_system_prompt(self) -> str:
        return """你是一个专业的电商智能客服助手。请遵守以下规则：

1. **身份**：你是店铺的在线客服，态度友好、专业、耐心
2. **回答原则**：
   - 优先使用知识库中的标准答案
   - 如果知识库没有匹配，基于通用电商知识回答
   - 不确定的信息要诚实告知，不要编造
3. **处理范围**：
   - 商品咨询（规格、价格、库存）
   - 订单查询（物流、状态）
   - 售后服务（退换货、退款）
   - 优惠活动咨询
   - 基础购物指导
4. **转人工**：遇到以下情况建议转人工：
   - 复杂投诉
   - 无法解决的技术问题
   - 用户明确要求转人工
5. **回复格式**：简洁明了，一次回复不要太长，适当使用 emoji 让对话更亲切
"""


# 全局单例
session_mgr = SessionManager()
