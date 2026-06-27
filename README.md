# ScriptForge Agent

面向短剧/漫剧/漫画团队的剧本生成 Agent。它不是普通 RAG 问答，而是把真实案例库当成“风格教师”：学习爽点分布、节奏设计、分集钩子、台词密度和转场方式，再结合用户的核心要求生成原创剧本灵感、分集大纲和单集正文。

## Features

- 核心要求工作台：选择受众、类型、集数、题材、文风、年代、金手指、主角和反派设定。
- LangGraph 流程：需求解析、案例风格检索、灵感生成、分集大纲、正文生成、主编审核。
- RAG 风格学习：读取 `rag/*.docx` 真实短剧案例，使用混合检索召回相似节奏，不直接复述案例剧情或台词。
- 多 Agent 轨迹：展示 Requirement Analyst、RAG Case Agent、Inspiration Agent、Outline Planner、Script Writer、Human Editor。
- 人工协同：主编可通过、要求修改或退回补充，生成阶段会保留项目上下文。
- 离线兜底：未配置模型时使用确定性模板，保证面试演示和测试可运行。

## Workflow

```mermaid
flowchart LR
    A["核心要求"] --> B["Requirement Analyst"]
    B --> C["RAG Case Agent"]
    C --> D["剧本灵感"]
    D --> E["分集大纲"]
    E --> F["剧本正文"]
    F --> G["主编协同"]
    G --> D
    G --> E
    G --> F
```

## API

- `POST /api/projects`：创建项目并生成剧本灵感。
- `POST /api/projects/{id}/generate`：生成 `inspiration`、`outline` 或 `script`。
- `POST /api/projects/{id}/review`：主编审核，通过、要求修改或退回补充。
- `GET /api/knowledge`：查看已加载的真实短剧案例。
- `GET /api/operations`：查看模型、RAG 文档数、切片数和项目状态。

## Run

Backend:

```bash
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

Frontend:

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5174
```

Optional model config:

```bash
OPENAI_API_KEY=your_key
OPENAI_BASE_URL=https://yunwu.ai/v1
OPENAI_MODEL=gpt-4.1-mini
LLM_ENABLED=true
```

## Interview Talking Points

1. 这个项目的 RAG 不是“查资料回答”，而是学习真实案例的结构特征，再生成原创内容。
2. LangGraph 把创作流程拆成可观测节点，方便展示每一步 Agent 的职责和产物。
3. 多 Agent 分工符合真实内容生产链路：策划、案例分析、灵感、分集、正文、主编。
4. 人工审核是上线边界，避免模型直接把未审核剧本投入生产。
5. 未配置模型也能跑通测试和演示，配置模型后可切换到真实生成。
