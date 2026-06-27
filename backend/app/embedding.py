"""阿里云 DashScope Embedding 配置"""

import os
from typing import Optional

from openai import OpenAI

# 阿里云 DashScope Embedding 配置
EMBEDDING_API_KEY = os.environ.get(
    "DASHSCOPE_API_KEY",
    "sk-ws-H.RPRDDHY.JsuX.MEUCIQCLT7af3uGb3bHGSvuTy00ShAydk3yznmcFne5HchBScwIgb4gOavef9LbhmxQNzhmRAPXCdCu47PBspWe1TsVVKeE"
)
EMBEDDING_BASE_URL = os.environ.get(
    "DASHSCOPE_BASE_URL",
    "https://dashscope.aliyuncs.com/compatible-mode/v1"
)
EMBEDDING_MODEL = os.environ.get(
    "DASHSCOPE_EMBEDDING_MODEL",
    "text-embedding-v4"
)

# OpenAI 客户端（DashScope 兼容 OpenAI API）
def _create_client() -> OpenAI:
    """创建 OpenAI 客户端实例"""
    return OpenAI(
        api_key=EMBEDDING_API_KEY,
        base_url=EMBEDDING_BASE_URL,
    )


def get_client() -> OpenAI:
    """获取 OpenAI 客户端实例"""
    return _create_client()


def get_embedding(text: str) -> list[float]:
    """获取文本的向量 embedding"""
    client = get_client()
    response = client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=text,
    )
    return list(response.data[0].embedding)


def get_embeddings_batch(texts: list[str]) -> list[list[float]]:
    """批量获取文本的向量 embedding"""
    if not texts:
        return []
    client = get_client()
    # DashScope 支持批量 embedding，最多 20 个文本
    batch_size = 20
    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        response = client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=batch,
        )
        for item in response.data:
            all_embeddings.append(list(item.embedding))
    return all_embeddings


def get_embedding_dimension() -> int:
    """获取 embedding 向量维度"""
    # text-embedding-v4 模型的向量维度是 1024
    return 1024