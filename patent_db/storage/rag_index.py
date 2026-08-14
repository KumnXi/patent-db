"""RAG 向量检索索引（TF-IDF，无重型依赖）

设计:
- 只索引有全文（claims）的专利（著录-only 不建向量，保持轻量）
- 分块: 说明书按段落切 chunk，权利要求整体
- 存储: rag_index.json.gz + vectors.npz + vectorizer.pkl（瘦身版）

用法:
    from patent_db.storage.rag_index import build_rag_index, RagIndex
    build_rag_index("data/patents.db")
    idx = RagIndex("data/rag_index")
    idx.load()
    results = idx.search("管道缺陷检测")
"""

from __future__ import annotations

import gzip
import json
import pickle
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer

from patent_db.storage.sqlite_store import PatentStore


def _chinese_tokenizer(text: str) -> list:
    """中文分词：jieba + 英文 token 混合"""
    import jieba
    tokens = []
    for part in re.findall(r"[\u4e00-\u9fff]+|[A-Za-z0-9]+", text):
        if re.match(r"^[\u4e00-\u9fff]+$", part):
            tokens.extend(jieba.lcut(part))
        else:
            tokens.append(part.lower())
    return [t for t in tokens if t.strip()]


class RagIndex:
    """TF-IDF 向量检索索引"""

    def __init__(self, storage_path: str | Path = "data/rag_index"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.chunks: List[dict] = []
        self.chunk_vectors = None
        self.vectorizer = None
        self.is_built = False

    # ── 构建 ────────────────────────────────────────
    def build(self, patents: List[dict]) -> Dict[str, int]:
        """从专利列表构建索引（只取有 claims 的）"""
        self.chunks = []
        for p in patents:
            pid = p["id"]
            claims = p.get("claims") or ""
            desc = p.get("description") or ""
            if not claims and not desc:
                continue
            # 权利要求整体一块
            if claims:
                self.chunks.append({"chunk_id": f"{pid}_claims", "patent_id": pid,
                                    "section_type": "claims", "text": claims,
                                    "metadata": {"title": p.get("title", ""), "ipc": p.get("ipc", "")}})
            # 说明书按段落分块（最长 2000 字）
            if desc:
                paras = [x.strip() for x in re.split(r"\n+", desc) if x.strip()]
                buf = ""
                idx = 0
                for para in paras:
                    if len(buf) + len(para) > 2000 and buf:
                        self.chunks.append({"chunk_id": f"{pid}_desc{idx}", "patent_id": pid,
                                            "section_type": "description", "text": buf,
                                            "metadata": {"title": p.get("title", ""), "ipc": p.get("ipc", "")}})
                        buf = ""
                        idx += 1
                    buf += para + "\n"
                if buf:
                    self.chunks.append({"chunk_id": f"{pid}_desc{idx}", "patent_id": pid,
                                        "section_type": "description", "text": buf,
                                        "metadata": {"title": p.get("title", ""), "ipc": p.get("ipc", "")}})

        texts = [c["text"] for c in self.chunks]
        if not texts:
            self.is_built = False
            return {"chunks": 0}
        self.vectorizer = TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 1),
            sublinear_tf=True,
            tokenizer=_chinese_tokenizer,
        )
        self.chunk_vectors = self.vectorizer.fit_transform(texts)
        self.is_built = True
        return {"chunks": len(self.chunks), "dim": self.chunk_vectors.shape[1]}

    # ── 检索 ────────────────────────────────────────
    def search(self, query: str, top_k: int = 5) -> List[dict]:
        """向量相似度检索"""
        if not self.is_built or self.chunk_vectors is None:
            return []
        q_vec = self.vectorizer.transform([query])
        from sklearn.metrics.pairwise import cosine_similarity
        scores = cosine_similarity(q_vec, self.chunk_vectors).flatten()
        top = np.argsort(scores)[::-1][:top_k]
        out = []
        for i in top:
            if scores[i] <= 0:
                continue
            out.append({**self.chunks[i], "score": float(scores[i])})
        return out

    # ── 持久化 ──────────────────────────────────────
    def save(self):
        data = {"chunks": self.chunks}
        with gzip.open(self.storage_path / "rag_index.json.gz", "wt", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        if self.chunk_vectors is not None:
            sp.save_npz(self.storage_path / "vectors.npz", self.chunk_vectors.tocsr())
        # vectorizer 瘦身保存（剥离 tokenizer 避免序列化整个对象）
        orig = getattr(self.vectorizer, "tokenizer", None)
        try:
            self.vectorizer.tokenizer = None
            with open(self.storage_path / "vectorizer.pkl", "wb") as f:
                pickle.dump(self.vectorizer, f)
        finally:
            self.vectorizer.tokenizer = orig

    def load(self):
        idx_gz = self.storage_path / "rag_index.json.gz"
        vec = self.storage_path / "vectors.npz"
        if not idx_gz.exists() or not vec.exists():
            return False
        with gzip.open(idx_gz, "rt", encoding="utf-8") as f:
            data = json.load(f)
        self.chunks = data.get("chunks", [])
        self.chunk_vectors = sp.load_npz(str(vec)).tocsr()
        pkl = self.storage_path / "vectorizer.pkl"
        if pkl.exists():
            with open(pkl, "rb") as f:
                self.vectorizer = pickle.load(f)
            if getattr(self.vectorizer, "tokenizer", None) is None:
                self.vectorizer.tokenizer = _chinese_tokenizer
        self.is_built = True
        return True

    def stats(self) -> dict:
        return {"chunks": len(self.chunks), "is_built": self.is_built}


def build_rag_index(db_path: str = "data/patents.db",
                    out_dir: str = "data/rag_index") -> Dict[str, int]:
    """从 SQLite 全量构建 RAG 索引（只索引有全文的）"""
    store = PatentStore(db_path)
    rows = store.search(has_fulltext=True, limit=100000)
    store.close()
    idx = RagIndex(out_dir)
    r = idx.build(rows)
    idx.save()
    print(f"RAG 索引构建完成: {r}")
    return r
