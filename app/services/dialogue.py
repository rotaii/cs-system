"""
对话引擎 - 核心对话处理
融合知识库检索 + LLM 生成
无 API Key 时自动降级为纯知识库匹配模式
"""
from typing import Optional
from openai import AsyncOpenAI
from app.core.config import settings
from app.core.logger import log
from app.services.knowledge import kb
from app.services.session import session_mgr, Session


class DialogueEngine:
    """对话引擎：知识库检索 → LLM 增强生成"""

    def __init__(self):
        self._llm_client: Optional[AsyncOpenAI] = None
        self._llm_available = False

    def _init_llm(self) -> bool:
        """初始化 LLM 客户端"""
        key = settings.LLM_API_KEY
        if not key or "***" in key:
            return False
        if self._llm_client is None:
            self._llm_client = AsyncOpenAI(
                api_key=key,
                base_url=settings.LLM_BASE_URL,
            )
        return True

    async def chat(self, user_id: str, message: str, channel: str = "web") -> dict:
        """
        处理用户消息，返回回复
        """
        # 1. 获取/创建会话
        session = await session_mgr.get_or_create_session(user_id, channel)

        # 2. 检查是否已转人工
        if session.is_human_handoff:
            return {
                "reply": "您的问题已转接人工客服，请稍候，客服即将接入。",
                "session_id": session.session_id,
                "turn_count": session.turn_count,
                "from_knowledge": False,
                "suggest_handoff": False,
            }

        # 3. 检查转人工关键词
        if self._is_handoff_request(message):
            await session_mgr.request_human_handoff(session.session_id)
            return {
                "reply": "好的，正在为您转接人工客服，请稍候...",
                "session_id": session.session_id,
                "turn_count": session.turn_count,
                "from_knowledge": False,
                "suggest_handoff": True,
            }

        # 4. 知识库检索
        kb_results = await kb.search(message, top_k=settings.TOP_K)

        # 5. 生成回复
        if kb_results and kb_results[0]["score"] > 0.85:
            # 高置信度匹配，直接用知识库答案
            reply = kb_results[0]["answer"]
            from_knowledge = True
            log.info(f"[KB直接命中] score={kb_results[0]['score']:.3f} | Q={message[:50]}")
        elif self._init_llm():
            # LLM 增强生成
            reply = await self._llm_reply(session, message, kb_results)
            from_knowledge = False
            log.info(f"[LLM生成] session={session.session_id} | Q={message[:50]}")
        elif kb_results:
            # 无 LLM，用知识库最佳匹配
            reply = kb_results[0]["answer"]
            from_knowledge = True
            log.info(f"[KB降级命中] score={kb_results[0]['score']:.3f} | Q={message[:50]}")
        else:
            # 兜底回复
            reply = "抱歉，我暂时无法回答这个问题。您可以回复「转人工」接入人工客服，或换个方式描述您的问题 🙏"
            from_knowledge = False
            log.info(f"[兜底回复] Q={message[:50]}")

        # 6. 保存消息
        await session_mgr.add_message(session.session_id, "user", message)
        await session_mgr.add_message(
            session.session_id, "assistant", reply,
            metadata={"from_knowledge": from_knowledge}
        )

        # 7. 检查是否需要建议转人工
        suggest_handoff = session.turn_count >= settings.MAX_AUTO_TURNS

        reply_text = reply
        if suggest_handoff:
            reply_text += "\n\n💡 如果您的问题还未解决，可以回复「转人工」接入人工客服。"

        return {
            "reply": reply_text,
            "session_id": session.session_id,
            "turn_count": session.turn_count,
            "from_knowledge": from_knowledge,
            "suggest_handoff": suggest_handoff,
        }

    async def _llm_reply(
        self, session: Session, message: str, kb_results: list[dict]
    ) -> str:
        """LLM 生成回复"""
        kb_context = ""
        if kb_results:
            kb_context = "\n\n## 参考知识库内容：\n"
            for i, r in enumerate(kb_results, 1):
                kb_context += f"{i}. [相似度:{r['score']:.2f}] Q: {r['question']}\n   A: {r['answer']}\n"

        history = await session_mgr.get_history(session.session_id, limit=16)

        messages = []
        for msg in history:
            if msg["role"] in ("system", "user", "assistant"):
                messages.append({"role": msg["role"], "content": msg["content"]})

        if kb_context:
            messages.insert(1, {"role": "system", "content": kb_context})

        messages.append({"role": "user", "content": message})

        try:
            resp = await self._llm_client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=messages,
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=settings.LLM_MAX_TOKENS,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            log.error(f"LLM 调用失败: {e}")
            if kb_results:
                return kb_results[0]["answer"]
            return "抱歉，系统暂时繁忙，请稍后再试或联系人工客服。"

    def _is_handoff_request(self, message: str) -> bool:
        """检测是否请求转人工"""
        return any(kw in message for kw in settings.HUMAN_TRANSFER_KEYWORDS)


# 全局单例
engine = DialogueEngine()
