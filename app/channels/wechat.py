"""
微信公众号 / 企业微信 消息处理
"""
import hashlib
import time
import xmltodict
from fastapi import APIRouter, Request, Response, Query
from fastapi.responses import PlainTextResponse
from app.services.dialogue import engine
from app.core.config import settings
from app.core.logger import log

router = APIRouter(tags=["微信渠道"])


# ==================== 微信公众号 ====================

@router.get("/wechat", summary="微信公众号验证")
async def wechat_verify(
    signature: str = Query(...),
    timestamp: str = Query(...),
    nonce: str = Query(...),
    echostr: str = Query(...),
):
    """微信公众号服务器验证"""
    if _check_signature(signature, timestamp, nonce, settings.WECHAT_TOKEN):
        return PlainTextResponse(echostr)
    return PlainTextResponse("验证失败", status_code=403)


@router.post("/wechat", summary="微信公众号消息处理")
async def wechat_message(request: Request):
    """处理微信公众号消息"""
    body = await request.body()
    xml_data = body.decode("utf-8")

    try:
        msg = xmltodict.parse(xml_data)["xml"]
    except Exception as e:
        log.error(f"微信消息解析失败: {e}")
        return PlainTextResponse("success")

    # 只处理文本消息
    msg_type = msg.get("MsgType")
    if msg_type != "text":
        return PlainTextResponse("success")

    from_user = msg["FromUserName"]
    to_user = msg["ToUserName"]
    content = msg["Content"].strip()

    log.info(f"[微信] {from_user}: {content}")

    # 调用对话引擎
    result = await engine.chat(
        user_id=from_user,
        message=content,
        channel="wechat",
    )

    # 构建微信 XML 响应
    reply_xml = _build_wechat_reply(
        from_user=to_user,
        to_user=from_user,
        content=result["reply"],
    )

    return Response(content=reply_xml, media_type="application/xml")


# ==================== 企业微信 ====================

@router.get("/wecom", summary="企业微信验证")
async def wecom_verify(
    msg_signature: str = Query(...),
    timestamp: str = Query(...),
    nonce: str = Query(...),
    echostr: str = Query(...),
):
    """企业微信服务器验证"""
    # 简化验证（生产环境需要解密 echostr）
    return PlainTextResponse(echostr)


@router.post("/wecom", summary="企业微信消息处理")
async def wecom_message(request: Request):
    """处理企业微信消息"""
    body = await request.body()
    xml_data = body.decode("utf-8")

    try:
        msg = xmltodict.parse(xml_data)["xml"]
    except Exception as e:
        log.error(f"企业微信消息解析失败: {e}")
        return PlainTextResponse("success")

    msg_type = msg.get("MsgType")
    if msg_type != "text":
        return PlainTextResponse("success")

    from_user = msg["FromUserName"]
    content = msg["Content"].strip()

    log.info(f"[企微] {from_user}: {content}")

    result = await engine.chat(
        user_id=from_user,
        message=content,
        channel="wecom",
    )

    reply_xml = _build_wechat_reply(
        from_user=settings.WECOM_AGENT_ID,
        to_user=from_user,
        content=result["reply"],
        agent_id=settings.WECOM_AGENT_ID,
    )

    return Response(content=reply_xml, media_type="application/xml")


# ==================== 工具函数 ====================

def _check_signature(signature: str, timestamp: str, nonce: str, token: str) -> bool:
    """验证微信签名"""
    items = sorted([token, timestamp, nonce])
    s = "".join(items)
    return hashlib.sha1(s.encode()).hexdigest() == signature


def _build_wechat_reply(
    from_user: str,
    to_user: str,
    content: str,
    agent_id: str = None,
) -> str:
    """构建微信 XML 回复"""
    timestamp = int(time.time())
    xml = f"""<xml>
<ToUserName><![CDATA[{to_user}]]></ToUserName>
<FromUserName><![CDATA[{from_user}]]></FromUserName>
<CreateTime>{timestamp}</CreateTime>
<MsgType><![CDATA[text]]></MsgType>
<Content><![CDATA[{content}]]></Content>
</xml>"""
    return xml
