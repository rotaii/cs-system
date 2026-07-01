"""
知识库管理 API
"""
from fastapi import APIRouter, HTTPException, UploadFile, File
from app.models.schemas import FAQItem, FAQBatchImport, FAQSearchRequest
from app.services.knowledge import kb
from app.core.logger import log
import json

router = APIRouter(prefix="/api/knowledge", tags=["知识库"])


@router.post("/import", summary="批量导入FAQ")
async def import_faq(batch: FAQBatchImport):
    """
    批量导入 FAQ 到知识库

    请求示例：
    ```json
    {
        "items": [
            {"question": "发货时间", "answer": "下单后48小时内发货", "category": "物流"},
            {"question": "退换货政策", "answer": "7天无理由退换", "category": "售后"}
        ]
    }
    ```
    """
    if not batch.items:
        raise HTTPException(status_code=400, detail="导入列表不能为空")

    faq_list = [item.model_dump() for item in batch.items]
    await kb.build_from_faq_list(faq_list)

    return {
        "message": f"成功导入 {len(faq_list)} 条FAQ",
        "count": len(faq_list),
    }


@router.post("/add", summary="添加单条FAQ")
async def add_faq(item: FAQItem):
    """动态添加单条 FAQ"""
    doc = await kb.add_faq(item.question, item.answer, item.category)
    return {"message": "添加成功", "faq": doc}


@router.delete("/delete/{doc_id}", summary="删除FAQ")
async def delete_faq(doc_id: str):
    """删除指定 FAQ"""
    success = await kb.delete_faq(doc_id)
    if not success:
        raise HTTPException(status_code=404, detail="FAQ不存在")
    return {"message": "删除成功", "doc_id": doc_id}


@router.get("/list", summary="查看所有FAQ")
async def list_faq():
    """获取知识库中所有 FAQ"""
    return {
        "count": len(kb.documents),
        "items": kb.documents,
    }


@router.post("/search", summary="知识库检索测试")
async def search_faq(req: FAQSearchRequest):
    """测试知识库检索效果"""
    results = await kb.search(req.query, top_k=req.top_k)
    return {
        "query": req.query,
        "results": results,
    }


@router.post("/upload", summary="上传FAQ文件")
async def upload_faq_file(file: UploadFile = File(...)):
    """
    上传 FAQ 文件（支持 JSON / CSV）

    JSON 格式: [{"question": "...", "answer": "...", "category": "..."}]
    CSV 格式: question,answer,category
    """
    content = await file.read()
    text = content.decode("utf-8")

    if file.filename.endswith(".json"):
        data = json.loads(text)
    elif file.filename.endswith(".csv"):
        import csv
        import io
        reader = csv.DictReader(io.StringIO(text))
        data = list(reader)
    else:
        raise HTTPException(status_code=400, detail="仅支持 .json 和 .csv 文件")

    # 验证格式
    for item in data:
        if "question" not in item or "answer" not in item:
            raise HTTPException(status_code=400, detail="每条FAQ必须包含 question 和 answer 字段")

    await kb.build_from_faq_list(data)
    return {"message": f"成功导入 {len(data)} 条FAQ", "count": len(data)}
