"""
智能客服系统 - FastAPI 主入口
"""
import os
import sys

# 确保项目根目录在 path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from app.core.config import settings
from app.core.logger import log
from app.services.knowledge import kb
from app.services.session import session_mgr
from app.api import chat, knowledge
from app.channels import wechat


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期"""
    log.info(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} 启动中...")

    # 初始化服务
    await session_mgr.init()
    await kb.init()

    # 创建日志目录
    os.makedirs("logs", exist_ok=True)

    log.info(f"✅ 系统就绪 | http://{settings.HOST}:{settings.PORT}")
    yield
    log.info("系统关闭")


# 创建 FastAPI 应用
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="电商智能客服系统 - 支持网页、微信公众号、企业微信",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件 & 模板
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# 注册路由
app.include_router(chat.router)
app.include_router(knowledge.router)
app.include_router(wechat.router)


@app.get("/", response_class=HTMLResponse, summary="聊天页面")
async def index(request: Request):
    """网页客服聊天界面"""
    return templates.TemplateResponse("chat.html", {"request": request})


@app.get("/admin", response_class=HTMLResponse, summary="管理后台")
async def admin(request: Request):
    """知识库管理界面"""
    return templates.TemplateResponse("admin.html", {"request": request})


@app.get("/health", summary="健康检查")
async def health():
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "knowledge_base_size": len(kb.documents),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
