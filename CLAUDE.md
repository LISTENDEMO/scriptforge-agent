# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build and Run Commands

### Backend (FastAPI + LangGraph)
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8010
```

### Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5174
npm run build   # Production build
npm run lint    # ESLint check
```

### Tests
```bash
cd backend && pytest                           # All backend tests
cd backend && pytest tests/test_api.py -v      # Single test file
cd frontend && npm run test:e2e                # Playwright E2E tests
```

## Architecture Overview

### Multi-Agent Workflow (LangGraph StateGraph)
```
retrieve_cases → create_inspiration/create_outline/create_script
                → quality_evaluation → review → END
```

**Agent Nodes** (defined in `backend/app/agent.py`):
- `retrieve_cases`: RAG 案例检索 (ChromaDB + DashScope embedding)
- `create_inspiration`: 灵感生成 (一句话主线 + 人物困境 + 情绪兑现)
- `create_outline`: 分集大纲 (每集钩子 + 场景列表)
- `create_script`: 剧本正文 (场次标题格式: "集号-场次号 场景名 日/夜 内/外")
- `quality_evaluation`: 质量评分 (节奏、爽点、台词、情绪维度)
- `review`: 主编审核 (人工协同边界)

### Data Flow
```
Frontend (React) → SSE Stream → FastAPI → LangGraph → LLM/DashScope
                                    ↓
              SQLite (projects) ← project_store
              ChromaDB (vectors) ← knowledge_base
```

### Storage
- `data/script_projects.db`: SQLite 项目数据库 (SQLAlchemy ORM)
- `data/chroma_db/`: ChromaDB 向量数据库 (DashScope text-embedding-v4, 1024 维)
- `rag/*.docx`: 23 个真实短剧案例文件

### Real-time Streaming (SSE)
- `backend/app/main.py`: `forward_chunk()` 函数推送 Agent 执行进度
- `frontend/src/App.tsx`: `applyAgentProgress()` 解析 SSE 事件更新 UI
- `localStorage`: 保存 `runningTask` 状态，刷新页面后恢复生成进度

## Key Files

| File | Purpose |
|------|---------|
| `backend/app/agent.py` | LangGraph StateGraph 定义，Agent 节点实现，创作方法论约束 |
| `backend/app/main.py` | FastAPI 端点，SSE 流式响应，AGENT_PLANS 定义 |
| `backend/app/schemas.py` | Pydantic 模型 (CoreRequirements, ScriptProjectRead, GenerateRequest) |
| `backend/app/project_store.py` | SQLite Repository (ProjectRepository class) |
| `backend/app/database.py` | SQLAlchemy ORM 模型 (ProjectModel) |
| `backend/app/knowledge.py` | RAG 知识库 (ScriptKnowledgeBase, 文档分块) |
| `backend/app/vector_store.py` | ChromaDB 操作 (add_documents, search_similar) |
| `backend/app/embedding.py` | DashScope embedding API (batch_size=20) |
| `backend/app/llm.py` | LLM 调用 (generate_with_llm, stream_with_llm) |
| `frontend/src/App.tsx` | React 主组件，SSE 解析，localStorage 状态恢复 |

## Important Patterns

### RAG Style Learning (Not Content Copying)
从 `rag/*.docx` 案例学习: 节奏、爽点、钩子、台词密度、反转方式
**禁止**: 照抄剧情、人名、桥段、台词

### Scene Title Format
```
"1-1 公司会议室 日 内"  → 第1集第1场，公司会议室，白天，室内
"2-3 街道 夜 外"       → 第2集第3场，街道，夜晚，室外
```

### SSE Event Format
```
data: {"type": "agent_progress", "agent": "Inspiration Agent", "status": "running"}
data: {"type": "agent_progress", "agent": "Quality Scoring Agent", "status": "completed"}
data: {"type": "chunk", "content": "生成的文本内容..."}
```

### DashScope Embedding Configuration
```python
EMBEDDING_API_KEY = "sk-ws-..."
EMBEDDING_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
EMBEDDING_MODEL = "text-embedding-v4"
batch_size = 20  # DashScope API 限制
```

### Environment Variables
```bash
OPENAI_API_KEY=your_key
OPENAI_BASE_URL=https://yunwu.ai/v1
OPENAI_MODEL=gpt-4.1-mini
LLM_ENABLED=true
FORCE_RAG_REINDEX=true  # 强制重新向量化入库
```

## Fallback Behavior

当 `LLM_ENABLED=false` 或无 API Key 时:
- `fallback_inspiration()`: 确定性模板生成灵感
- `fallback_outline()`: 确定性模板生成大纲
- `fallback_script()`: 确定性模板生成剧本
- 保证演示和测试可运行