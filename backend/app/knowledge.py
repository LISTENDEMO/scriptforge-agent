"""RAG 知识库 - 使用 ChromaDB + DashScope Embedding"""

import hashlib
import os
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from defusedxml.ElementTree import fromstring

from .embedding import get_embeddings_batch
from .vector_store import add_documents, search_similar, count_documents, reset_collection, has_documents

DOMAIN_TERMS = (
    "短剧", "分集", "大纲", "正文", "钩子", "反转", "爽点", "女频", "男频", "剧本杀",
    "末世", "古代", "现代", "豪门", "复仇", "虐恋", "甜宠", "权谋", "修罗场",
    "金手指", "无金手指", "主角人设", "反派人设", "一卡", "二卡", "三幕",
    "开篇爆点", "情绪价值", "打脸", "逆袭", "悬念", "高潮", "人物弧光",
)


@dataclass(frozen=True)
class KnowledgeDocument:
    title: str
    source: str
    content: str


@dataclass(frozen=True)
class KnowledgeChunk:
    title: str
    source: str
    content: str
    chunk_id: str


def docx_text(path: Path) -> str:
    """解析 docx 文件内容"""
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml")
    root = fromstring(xml)
    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs: list[str] = []
    for paragraph in root.iter(f"{namespace}p"):
        parts = [node.text for node in paragraph.iter(f"{namespace}t") if node.text]
        text = "".join(parts).strip()
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)


def chunk_text(text: str, max_chars: int = 900, overlap: int = 120) -> list[str]:
    """将文本分块"""
    paragraphs = [item.strip() for item in re.split(r"\n+", text) if item.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if current and len(current) + len(paragraph) > max_chars:
            chunks.append(current.strip())
            current = current[-overlap:] if overlap else ""
        current = f"{current}\n{paragraph}".strip()
    if current:
        chunks.append(current.strip())
    return chunks


def clean_title(path: Path) -> str:
    """清理文档标题"""
    title = path.stem
    title = re.sub(r"短剧剧本全集|全剧本|剧本|1-\d+集|\(\d+\)", "", title)
    return title.strip(" _-")


class ScriptKnowledgeBase:
    """短剧知识库"""

    def __init__(self) -> None:
        root = Path(__file__).resolve().parents[2] / "rag"
        if not root.exists():
            print(f"[WARN] RAG directory not found: {root}")
            self.documents: list[KnowledgeDocument] = []
            self.chunks: list[KnowledgeChunk] = []
            return

        # 加载文档
        self.documents: list[KnowledgeDocument] = []
        for path in sorted(root.glob("*.docx")):
            try:
                content = docx_text(path)
            except Exception as e:
                print(f"[WARN] Failed to parse {path.name}: {e}")
                content = ""
            if content:
                self.documents.append(KnowledgeDocument(title=clean_title(path), source=path.name, content=content))

        # 分块
        self.chunks = [
            KnowledgeChunk(
                title=document.title,
                source=document.source,
                content=content,
                chunk_id=f"{document.source}#{index}",
            )
            for document in self.documents
            for index, content in enumerate(chunk_text(document.content))
        ]

        # 向量化入库（如果向量库没有数据）
        self._ensure_vectorized()

    def _ensure_vectorized(self) -> None:
        """确保文档已向量化入库"""
        if not self.chunks:
            return

        # 检查是否需要强制重新入库
        force_reindex = os.environ.get("FORCE_RAG_REINDEX", "false").lower() == "true"
        if force_reindex:
            print("[INFO] 强制重新向量化入库...")
            reset_collection()

        # 如果向量库已有数据，跳过入库
        existing_count = count_documents()
        if existing_count > 0 and not force_reindex:
            print(f"[INFO] ChromaDB 已有 {existing_count} 条向量数据，跳过入库")
            return

        # 批量向量化入库
        print(f"[INFO] 开始向量化入库 {len(self.chunks)} 个文档块...")
        ids = [chunk.chunk_id for chunk in self.chunks]
        documents = [chunk.content for chunk in self.chunks]
        metadatas = [{"title": chunk.title, "source": chunk.source} for chunk in self.chunks]

        # 批量获取 embedding（分批处理，避免超出 API 限制）
        batch_size = 20  # DashScope API 限制最多 20 个文本
        for i in range(0, len(self.chunks), batch_size):
            batch_ids = ids[i:i + batch_size]
            batch_docs = documents[i:i + batch_size]
            batch_metas = metadatas[i:i + batch_size]
            try:
                embeddings = get_embeddings_batch(batch_docs)
                add_documents(
                    ids=batch_ids,
                    documents=batch_docs,
                    metadatas=batch_metas,
                    embeddings=embeddings,
                )
                print(f"[INFO] 已入库 {i + len(batch_ids)}/{len(self.chunks)} 个文档块")
            except Exception as e:
                print(f"[WARN] 向量化入库失败 (batch {i}): {e}")

        print(f"[INFO] 向量化入库完成，ChromaDB 共 {count_documents()} 条数据")

    def search(self, query: str, limit: int = 5) -> list[dict]:
        """搜索相似文档"""
        if not has_documents():
            return []
        return search_similar(query, limit)


# 全局知识库实例
knowledge_base = ScriptKnowledgeBase()