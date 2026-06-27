# ScriptForge Agent Architecture

```mermaid
flowchart TD
    A["核心要求表单"] --> B["Requirement Analyst"]
    B --> C["RAG Case Agent"]
    C --> D["Inspiration Agent"]
    D --> E["Outline Planner"]
    E --> F["Script Writer Agent"]
    F --> G["Human Editor"]
    G --> H["通过 / 修改 / 退回补充"]
```

## Backend

- FastAPI 提供项目创建、阶段生成、案例库、运营状态和主编审核接口。
- LangGraph 编排创作流程，节点之间共享项目上下文、当前阶段、备注和目标集数。
- `knowledge.py` 直接读取 `rag/*.docx`，抽取文本后切片，使用 BM25 + hash-vector 混合检索。
- RAG 输出只作为风格参考：学习爽点、节奏、钩子、台词密度和分集结构，提示词明确禁止照抄或改写原案例剧情。
- `llm.py` 使用 OpenAI-compatible Chat API；未配置模型时回退到确定性模板，便于 CI 和面试演示。

## Frontend

- React + Vite 单页工作台。
- 左侧收集核心要求，右侧按阶段展示剧本灵感、分集大纲和剧本正文。
- 每次生成后展示多 Agent 执行轨迹、RAG 案例风格参考和主编协同区。
- 响应式布局覆盖桌面端和移动端，适合现场展示。

## Data Boundary

- 案例库不是版权素材池，不把原文直接拼进结果。
- 模型产物默认处于 `awaiting_editor`，必须经过人工审核才能进入生产。
- 项目状态目前使用内存存储，面试可扩展为 PostgreSQL、对象存储和版本化生成记录。
