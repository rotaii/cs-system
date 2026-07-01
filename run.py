#!/usr/bin/env python3
"""
启动脚本 - 初始化知识库 + 启动服务
"""
import asyncio
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.config import settings
from app.core.logger import log
from app.services.knowledge import kb


async def init_knowledge_base():
    """初始化知识库（如果没有索引则从示例数据构建）"""
    await kb.init()

    if len(kb.documents) == 0:
        sample_path = os.path.join(settings.KNOWLEDGE_DIR, "sample_faq.json")
        if os.path.exists(sample_path):
            log.info("检测到示例FAQ，正在构建知识库索引...")
            with open(sample_path, "r", encoding="utf-8") as f:
                faq_list = json.load(f)
            await kb.build_from_faq_list(faq_list)
            log.info(f"知识库初始化完成: {len(faq_list)} 条FAQ")
        else:
            log.warning("知识库为空，请通过管理后台导入FAQ")


def main():
    import uvicorn

    # 检查环境变量
    if not settings.LLM_API_KEY:
        log.warning("⚠️  未设置 LLM_API_KEY，LLM 功能将不可用")
        log.warning("   请在 .env 文件中配置 LLM_API_KEY")

    # 初始化知识库
    asyncio.run(init_knowledge_base())

    # 启动服务
    log.info(f"🚀 启动 {settings.APP_NAME}")
    log.info(f"   聊天页面: http://localhost:{settings.PORT}")
    log.info(f"   管理后台: http://localhost:{settings.PORT}/admin")
    log.info(f"   API 文档: http://localhost:{settings.PORT}/docs")

    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )


if __name__ == "__main__":
    main()
