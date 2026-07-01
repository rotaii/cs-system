"""
知识库管理 - FAQ 向量检索
支持：文档导入、向量构建、语义检索
兜底：无 API Key 时自动切换本地 TF-IDF 向量化
"""
import os
import json
import hashlib
import re
import numpy as np
import jieba
from typing import Optional
from openai import AsyncOpenAI
from app.core.config import settings
from app.core.logger import log


class KnowledgeBase:
    """FAQ 知识库 + 向量检索"""

    def __init__(self):
        self.vectors: Optional[np.ndarray] = None
        self.documents: list[dict] = []
        self.vocab: list[str] = []  # 词汇表（本地模式）
        self._embed_client: Optional[AsyncOpenAI] = None
        self._index_path = settings.VECTOR_INDEX_PATH
        self._docs_path = os.path.join(settings.KNOWLEDGE_DIR, "documents.json")
        self._vocab_path = os.path.join(settings.KNOWLEDGE_DIR, "vocab.json")
        self._use_api = False

    # 停用词
    STOPWORDS = {"的", "了", "是", "在", "我", "有", "和", "就", "不", "人",
                 "都", "一", "一个", "上", "也", "很", "到", "说", "要", "去",
                 "你", "会", "着", "没有", "看", "好", "自己", "这", "他", "她",
                 "吗", "什么", "怎么", "如何", "哪", "哪些", "可以", "能", "请",
                 "那", "呢", "吧", "啊", "嗯", "哦", "呀", "请问", "想", "知道"}

    def _init_client(self) -> bool:
        key = settings.EMBEDDING_API_KEY or settings.LLM_API_KEY
        if not key or "***" in key:
            return False
        if self._embed_client is None:
            self._embed_client = AsyncOpenAI(
                api_key=key,
                base_url=settings.EMBEDDING_BASE_URL,
            )
        return True

    async def init(self):
        """初始化：加载已有索引或从文档构建"""
        os.makedirs(settings.KNOWLEDGE_DIR, exist_ok=True)
        self._use_api = self._init_client()
        if self._use_api:
            log.info("Embedding 模式: 远程 API")
        else:
            log.info("Embedding 模式: 本地 TF-IDF (无需 API Key)")

        if os.path.exists(f"{self._index_path}.npy") and os.path.exists(self._docs_path):
            await self._load_index()
            log.info(f"知识库加载完成: {len(self.documents)} 条FAQ")
        else:
            log.info("知识库为空，等待导入文档")

    def _tokenize(self, text: str) -> list[str]:
        """分词 + 过滤"""
        words = jieba.cut(text)
        return [w.strip().lower() for w in words
                if len(w.strip()) > 1 and w.strip() not in self.STOPWORDS
                and not re.match(r'^[\d\s\W]+$', w)]

    def _build_vocab(self, texts: list[str]) -> list[str]:
        """从文本构建词汇表"""
        all_words = set()
        for text in texts:
            all_words.update(self._tokenize(text))
        return sorted(all_words)

    def _text_to_vector(self, text: str, word_to_idx: dict, dim: int) -> np.ndarray:
        """文本转 TF 向量"""
        vec = np.zeros(dim, dtype=np.float32)
        words = self._tokenize(text)
        for w in words:
            if w in word_to_idx:
                vec[word_to_idx[w]] += 1
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm
        return vec

    def _texts_to_vectors(self, texts: list[str]) -> tuple[np.ndarray, list[str]]:
        """批量文本转向量，返回 (向量矩阵, 词汇表)"""
        vocab = self._build_vocab(texts)
        word_to_idx = {w: i for i, w in enumerate(vocab)}
        dim = len(vocab)

        if dim == 0:
            return np.zeros((len(texts), 1), dtype=np.float32), vocab

        vectors = np.zeros((len(texts), dim), dtype=np.float32)
        for i, text in enumerate(texts):
            vectors[i] = self._text_to_vector(text, word_to_idx, dim)

        return vectors, vocab

    async def _get_embeddings(self, texts: list[str]) -> np.ndarray:
        """远程 Embedding API"""
        resp = await self._embed_client.embeddings.create(
            model=settings.EMBEDDING_MODEL,
            input=texts,
        )
        vectors = [item.embedding for item in resp.data]
        return np.array(vectors, dtype=np.float32)

    async def build_from_faq_list(self, faq_list: list[dict]):
        """从 FAQ 列表构建知识库"""
        self.documents = []
        for faq in faq_list:
            doc_id = hashlib.md5(faq["question"].encode()).hexdigest()[:12]
            self.documents.append({
                "id": doc_id,
                "question": faq["question"],
                "answer": faq["answer"],
                "category": faq.get("category", "通用"),
            })

        questions = [d["question"] for d in self.documents]

        if self._use_api:
            try:
                vectors = await self._get_embeddings(questions)
                self.vocab = []  # API 模式不需要词汇表
            except Exception as e:
                log.warning(f"Embedding API 失败，切换本地模式: {e}")
                self._use_api = False
                vectors, self.vocab = self._texts_to_vectors(questions)
        else:
            vectors, self.vocab = self._texts_to_vectors(questions)

        # L2 归一化
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1
        self.vectors = vectors / norms

        self._save_index()
        log.info(f"知识库构建完成: {len(self.documents)} 条FAQ, 向量维度={vectors.shape[1]}")

    async def search(self, query: str, top_k: int = None) -> list[dict]:
        """语义检索"""
        if self.vectors is None or len(self.documents) == 0:
            return []

        top_k = top_k or settings.TOP_K

        # query 向量化
        if self._use_api and self._embed_client:
            try:
                q_vec = await self._get_embeddings([query])
            except Exception:
                q_vec = self._query_to_local_vector(query)
        else:
            q_vec = self._query_to_local_vector(query)

        norms = np.linalg.norm(q_vec, axis=1, keepdims=True)
        norms[norms == 0] = 1
        q_vec = q_vec / norms

        # 余弦相似度
        scores = (self.vectors @ q_vec.T).flatten()

        top_k = min(top_k, len(self.documents))
        top_indices = np.argsort(scores)[::-1][:top_k]

        results = []
        for idx in top_indices:
            score = float(scores[idx])
            if score < settings.SIMILARITY_THRESHOLD:
                continue
            doc = self.documents[idx].copy()
            doc["score"] = score
            results.append(doc)

        return results

    def _query_to_local_vector(self, query: str) -> np.ndarray:
        """用持久化的词汇表将 query 转为向量"""
        if not self.vocab:
            return np.zeros((1, 1), dtype=np.float32)
        word_to_idx = {w: i for i, w in enumerate(self.vocab)}
        vec = self._text_to_vector(query, word_to_idx, len(self.vocab))
        return vec.reshape(1, -1)

    async def add_faq(self, question: str, answer: str, category: str = "通用") -> dict:
        """动态添加单条 FAQ"""
        doc_id = hashlib.md5(question.encode()).hexdigest()[:12]

        if self._use_api and self._embed_client:
            try:
                vectors = await self._get_embeddings([question])
            except Exception:
                vectors, new_vocab = self._texts_to_vectors([question])
                self._merge_vocab(new_vocab)
        else:
            # 需要重建整个索引以保持词汇表一致
            self.documents.append({
                "id": doc_id, "question": question,
                "answer": answer, "category": category,
            })
            questions = [d["question"] for d in self.documents]
            vectors, self.vocab = self._texts_to_vectors(questions)
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            norms[norms == 0] = 1
            self.vectors = vectors / norms
            self._save_index()
            return {"id": doc_id, "question": question, "answer": answer, "category": category}

        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1
        vectors = vectors / norms

        if self.vectors is None:
            self.vectors = vectors
        else:
            self.vectors = np.vstack([self.vectors, vectors])

        doc = {"id": doc_id, "question": question, "answer": answer, "category": category}
        self.documents.append(doc)
        self._save_index()
        return doc

    def _merge_vocab(self, new_words: list[str]):
        """合并词汇表"""
        combined = set(self.vocab) | set(new_words)
        self.vocab = sorted(combined)

    async def delete_faq(self, doc_id: str) -> bool:
        """删除 FAQ"""
        new_docs = [d for d in self.documents if d["id"] != doc_id]
        if len(new_docs) == len(self.documents):
            return False
        self.documents = new_docs
        if self.documents:
            await self.build_from_faq_list(self.documents)
        else:
            self.vectors = None
            self.vocab = []
            for ext in [".npy"]:
                path = f"{self._index_path}{ext}"
                if os.path.exists(path):
                    os.remove(path)
        return True

    def _save_index(self):
        """保存索引、文档、词汇表"""
        os.makedirs(os.path.dirname(self._index_path) or ".", exist_ok=True)
        np.save(f"{self._index_path}.npy", self.vectors)
        with open(self._docs_path, "w", encoding="utf-8") as f:
            json.dump(self.documents, f, ensure_ascii=False, indent=2)
        with open(self._vocab_path, "w", encoding="utf-8") as f:
            json.dump(self.vocab, f, ensure_ascii=False)

    async def _load_index(self):
        """加载索引、文档、词汇表"""
        self.vectors = np.load(f"{self._index_path}.npy")
        with open(self._docs_path, "r", encoding="utf-8") as f:
            self.documents = json.load(f)
        if os.path.exists(self._vocab_path):
            with open(self._vocab_path, "r", encoding="utf-8") as f:
                self.vocab = json.load(f)


# 全局单例
kb = KnowledgeBase()
