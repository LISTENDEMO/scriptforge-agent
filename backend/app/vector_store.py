"""ChromaDB 向量数据库操作"""

import os
from pathlib import Path
from typing import Optional

import chromadb
from chromadb.config import Settings

from .embedding import get_embedding, get_embeddings_batch

# ChromaDB 路径配置
CHROMA_DB_PATH = os.environ.get(
    "CHROMA_DB_PATH",
    str(Path(__file__).resolve().parents[2] / "data" / "chroma_db")
)

# 确保 ChromaDB 目录存在
Path(CHROMA_DB_PATH).parent.mkdir(parents=True, exist_ok=True)

# ChromaDB 客户端
def _create_client() -> chromadb.Client:
    """创建 ChromaDB 客户端"""
    return chromadb.PersistentClient(
        path=CHROMA_DB_PATH,
        settings=Settings(
            anonymized_telemetry=False,  # 禁用遥测
            allow_reset=True,
        )
    )


def get_client() -> chromadb.Client:
    """获取 ChromaDB 客户端"""
    return _create_client()


def _create_collection() -> chromadb.Collection:
    """创建 ChromaDB collection"""
    client = get_client()
    return client.get_or_create_collection(
        name="script_cases",
        metadata={"hnsw:space": "cosine"},  # 使用余弦相似度
    )


def get_collection() -> chromadb.Collection:
    """获取 ChromaDB collection"""
    return _create_collection()


def add_documents(
    ids: list[str],
    documents: list[str],
    metadatas: list[dict],
    embeddings: Optional[list[list[float]]] = None,
) -> None:
    """添加文档到向量库"""
    collection = get_collection()
    if embeddings is None:
        embeddings = get_embeddings_batch(documents)
    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )


def search_similar(query: str, limit: int = 5) -> list[dict]:
    """搜索相似的文档"""
    collection = get_collection()
    query_embedding = get_embedding(query)
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=limit,
        include=["documents", "metadatas", "distances"],
    )

    # 格式化返回结果
    formatted_results = []
    if results["ids"] and results["ids"][0]:
        for i, id_ in enumerate(results["ids"][0]):
            distance = results["distances"][0][i] if results["distances"] else 0.0
            # 余弦距离转换为相似度分数 (1 - distance)
            score = 1.0 - distance
            formatted_results.append({
                "chunk_id": id_,
                "content": results["documents"][0][i] if results["documents"] else "",
                "title": results["metadatas"][0][i].get("title", "") if results["metadatas"] else "",
                "source": results["metadatas"][0][i].get("source", "") if results["metadatas"] else "",
                "score": round(score, 3),
                "vector_score": round(score, 3),
                "keyword_score": 0.0,  # 纯向量检索，无关键词分数
                "retrieval": "dashscope_embedding_chromadb",
            })
    return formatted_results


def count_documents() -> int:
    """获取向量库中的文档数量"""
    collection = get_collection()
    return collection.count()


def reset_collection() -> None:
    """重置 collection（清空所有数据）"""
    client = get_client()
    client.delete_collection("script_cases")
    # 重新创建 collection
    get_collection()


def has_documents() -> bool:
    """检查向量库是否有数据"""
    return count_documents() > 0