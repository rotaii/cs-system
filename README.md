# 🤖 智能客服系统

电商行业智能客服，支持网页 + 微信公众号 + 企业微信三渠道接入。

## ✨ 功能特性

| 功能 | 说明 |
|------|------|
| **FAQ 自动回复** | 基于向量检索的语义匹配，高置信度直接回复 |
| **LLM 增强生成** | 知识库无精确匹配时，LLM 结合上下文生成回答 |
| **多轮对话** | Redis 存储会话上下文，支持连续对话 |
| **转人工** | 关键词触发 + 超轮次自动建议转人工 |
| **知识库管理** | Web 管理后台，支持增删改查 + 文件导入 |
| **多渠道** | 网页聊天组件 / 微信公众号 / 企业微信 |

## 🏗️ 技术架构

```
┌─────────────┐  ┌──────────────┐  ┌──────────────┐
│   网页前端   │  │  微信公众号   │  │   企业微信    │
└──────┬──────┘  └──────┬───────┘  └──────┬───────┘
       │                │                  │
       └────────────────┼──────────────────┘
                        │
                ┌───────▼────────┐
                │   FastAPI 网关  │
                └───────┬────────┘
                        │
           ┌────────────┼────────────┐
           │            │            │
    ┌──────▼──────┐ ┌───▼────┐ ┌────▼─────┐
    │  对话引擎   │ │知识库  │ │会话管理  │
    │ (LLM生成)  │ │(FAISS) │ │ (Redis)  │
    └─────────────┘ └────────┘ └──────────┘
```

## 🚀 快速开始

### 1. 环境准备

```bash
# 克隆项目
cd cs-system

# 复制配置
cp .env.example .env

# 编辑 .env，填入 LLM API Key
vim .env
```

### 2. 安装依赖

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 安装
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 3. 启动 Redis

```bash
# 方式一：直接启动
redis-server

# 方式二：Docker
docker run -d --name redis -p 6379:6379 redis:7-alpine
```

### 4. 启动服务

```bash
python run.py
```

访问：
- 💬 聊天页面：http://localhost:8000
- 📚 管理后台：http://localhost:8000/admin
- 📖 API 文档：http://localhost:8000/docs

### Docker 一键部署

```bash
# 配置 .env 后
docker-compose up -d
```

## 📡 API 接口

### 聊天接口

```bash
curl -X POST http://localhost:8000/api/chat/send \
  -H "Content-Type: application/json" \
  -d '{"user_id": "user_001", "message": "发货时间是多久？", "channel": "web"}'
```

响应：
```json
{
  "reply": "下单后48小时内发货，节假日顺延 📦",
  "session_id": "a1b2c3d4e5f6",
  "turn_count": 1,
  "from_knowledge": true,
  "suggest_handoff": false
}
```

### 知识库管理

```bash
# 添加 FAQ
curl -X POST http://localhost:8000/api/knowledge/add \
  -H "Content-Type: application/json" \
  -d '{"question": "支持货到付款吗？", "answer": "暂不支持货到付款", "category": "支付"}'

# 批量导入
curl -X POST http://localhost:8000/api/knowledge/import \
  -H "Content-Type: application/json" \
  -d '{"items": [{"question": "...", "answer": "...", "category": "..."}]}'

# 搜索测试
curl -X POST http://localhost:8000/api/knowledge/search \
  -H "Content-Type: application/json" \
  -d '{"query": "怎么退款", "top_k": 5}'
```

## 🔧 支持的 LLM

| 模型 | BASE_URL | MODEL |
|------|----------|-------|
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` |
| 通义千问 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-turbo` |
| Moonshot | `https://api.moonshot.cn/v1` | `moonshot-v1-8k` |
| 本地模型 | `http://localhost:11434/v1` | `qwen2.5` |

## 📁 项目结构

```
cs-system/
├── app/
│   ├── api/              # API 路由
│   │   ├── chat.py       # 聊天接口
│   │   └── knowledge.py  # 知识库管理接口
│   ├── channels/         # 渠道接入
│   │   └── wechat.py     # 微信公众号/企业微信
│   ├── core/             # 核心配置
│   │   ├── config.py     # 系统配置
│   │   └── logger.py     # 日志
│   ├── models/           # 数据模型
│   │   └── schemas.py    # Pydantic schemas
│   ├── services/         # 业务逻辑
│   │   ├── dialogue.py   # 对话引擎
│   │   ├── knowledge.py  # 知识库
│   │   └── session.py    # 会话管理
│   └── main.py           # FastAPI 入口
├── knowledge/            # 知识库数据
│   └── sample_faq.json   # 示例 FAQ
├── static/               # 前端静态文件
├── templates/            # HTML 模板
├── docker-compose.yml    # Docker 编排
├── Dockerfile            # 容器构建
├── requirements.txt      # Python 依赖
├── .env.example          # 配置模板
└── run.py                # 启动脚本
```

## 🎯 对话流程

```
用户消息 → 会话管理（获取/创建会话）
  → 转人工检测 → 是 → 标记转人工，返回提示
  → 知识库检索（FAISS 向量搜索）
    → 相似度 > 0.85 → 直接返回知识库答案
    → 相似度 0.65~0.85 → LLM 结合知识库上下文生成
    → 相似度 < 0.65 → LLM 自由生成（通用电商知识）
  → 保存对话记录
  → 检查轮次 → 超过阈值建议转人工
```
