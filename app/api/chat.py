"""
聊天 API 路由
"""
from fastapi import APIRouter, HTTPException
from app.models.schemas import ChatRequest, ChatResponse
from app.services.dialogue import engine
from app.core.logger import log

router = APIRouter(prefix="/api/chat", tags=["聊天"])


@router.post("/send", response_model=ChatResponse, summary="发送消息")
async def send_message(req: ChatRequest):
    """
    发送消息并获取智能客服回复

    - **user_id**: 用户唯一标识（如微信openid、网页用户ID）
    - **message**: 用户发送的消息
    - **channel**: 渠道标识（web / wechat / wecom）
    """
    try:
        result = await engine.chat(
            user_id=req.user_id,
            message=req.message,
            channel=req.channel,
        )
        return ChatResponse(**result)
    except Exception as e:
        log.error(f"聊天处理异常: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="系统处理异常，请稍后重试")


@router.post("/end/{session_id}", summary="结束会话")
async def end_session(session_id: str):
    """主动结束会话"""
    from app.services.session import session_mgr
    await session_mgr.end_session(session_id)
    return {"message": "会话已结束", "session_id": session_id}
