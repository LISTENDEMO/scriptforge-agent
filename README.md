# ScriptForge Agent

面向短剧/漫剧/漫画团队的剧本生成 Agent。它不是普通 RAG 问答，而是把真实案例库当成”风格教师”：学习爽点分布、节奏设计、分集钩子、台词密度和转场方式，再结合用户的核心要求生成原创剧本灵感、分集大纲和单集正文。

## 系统架构

### LangGraph 工作流编排

```mermaid
graph TB
    A[核心要求表单<br/>受众/类型/集数/题材] --> B[Requirement Analyst Agent]
    
    B --> C[解析核心要求<br/>生成创作约束]
    C --> D[RAG Case Agent]
    
    D --> E[检索相似案例<br/>学习风格特征]
    E --> F[生成创作方法论<br/>方法指南]
    F --> G{生成阶段选择}
    
    G -->|灵感阶段| H[Inspiration Agent]
    G -->|大纲阶段| I[Outline Planner Agent]
    G -->|正文阶段| J[Script Writer Agent]
    
    H --> K[生成剧本灵感<br/>一句话主线+情绪点]
    K --> L[Continuity Editor Agent]
    
    I --> M[生成分集大纲<br/>每集钩子+反转]
    M --> L
    
    J --> N[生成剧本正文<br/>场景+台词+动作]
    N --> L
    
    L --> O[一致性检查<br/>人物/设定/集号校验]
    O --> P[Quality Scoring Agent]
    
    P --> Q[质量评分<br/>6维度评估]
    Q --> R{质量是否达标?}
    
    R -->|不达标| S[Revision Agent]
    S --> T[定向修改<br/>针对性改进]
    T --> H
    
    R -->|达标| U[Publisher Agent]
    U --> V[发布候选版本<br/>进入审核队列]
    V --> W[Editor Review Agent<br/>人工审核]
    
    W --> X{主编决策}
    X -->|通过| Y[Approved<br/>批准上线]
    X -->|修改| Z[Needs Revision<br/>返回修改]
    X -->|退回| AA[Returned<br/>退回补充需求]
    
    Z --> H
    AA --> B
    
    style B fill:#4A90E2,color:#fff
    style D fill:#50C878,color:#fff
    style H fill:#FFD700,color:#fff
    style I fill:#FFD700,color:#fff
    style J fill:#FFD700,color:#fff
    style L fill:#FFA500,color:#fff
    style P fill:#FF6B6B,color:#fff
    style W fill:#00CED1,color:#fff
```

### 多 Agent 协作流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant R as Requirement Analyst
    participant C as RAG Case Agent
    participant I as Inspiration Agent
    participant O as Outline Planner
    participant S as Script Writer
    participant Q as Quality Agent
    participant E as Human Editor
    
    U->>R: 提交核心要求<br/>受众/类型/集数/题材
    R->>R: 解析创作约束<br/>生成需求分析
    
    R->>C: 提交需求分析
    C->>C: 检索相似案例<br/>学习风格特征
    C->>C: 提取爽点/节奏/钩子<br/>生成方法论
    
    C->>I: 提交方法论指南
    I->>I: 生成剧本灵感<br/>一句话主线+情绪点
    
    I->>O: 提交灵感
    O->>O: 生成分集大纲<br/>每集钩子+反转
    
    O->>S: 提交大纲
    S->>S: 生成剧本正文<br/>场景+台词+动作
    
    S->>Q: 提交正文
    Q->>Q: 质量评分<br/>6维度评估
    
    alt 质量不达标
        Q->>I: 返回修改<br/>定向改进
        I->>O: 重新生成
        O->>S: 重新生成
        S->>Q: 重新评分
    else 质量达标
        Q->>E: 提交审核<br/>进入审核队列
        E->>E: 人工审核<br/>主编决策
        
        alt 通过
            E->>U: 批准上线<br/>Approved
        else 修改
            E->>I: 返回修改<br/>Needs Revision
        else 退回
            E->>R: 退回补充<br/>Returned
        end
    end
```

### RAG 知识库架构

```mermaid
graph TB
    A[RAG 知识库<br/>真实短剧案例] --> B[案例文档解析<br/>DOCX 文本抽取]
    
    B --> C[文本分块<br/>Chunk 切片]
    C --> D[领域术语识别<br/>短剧专业词汇]
    D --> E[向量嵌入<br/>DashScope Embedding]
    
    E --> F[ChromaDB 存储<br/>向量数据库]
    F --> G[混合检索引擎]
    
    G --> H[BM25 关键词检索]
    G --> I[向量相似度检索]
    H --> J[结果融合排序]
    I --> J
    
    J --> K[风格特征提取]
    K --> L[爽点分布分析]
    K --> M[节奏设计学习]
    K --> N[钩子方式识别]
    K --> O[台词密度统计]
    
    L --> P[创作方法论生成<br/>风格教师输出]
    M --> P
    N --> P
    O --> P
    
    P --> Q[注入创作提示<br/>指导 Agent 生成]
    
    style A fill:#50C878,color:#fff
    style F fill:#00CED1,color:#fff
    style G fill:#FFA500,color:#fff
    style P fill:#FFD700,color:#fff
```

**RAG 学习内容**（不直接照抄）：
- ✅ 爽点分布节奏（情绪高潮时间点）
- ✅ 分集钩子设计（每集结尾悬念）
- ✅ 台词密度控制（对话长度节奏）
- ✅ 转场方式参考（场景切换技巧）
- ✅ 开篇爆点结构（黄金开场模式）

**禁止内容**（避免版权风险）：
- ❌ 直接复制剧情情节
- ❌ 照搬人名和桥段
- ❌ 复述原案例台词
- ❌ 改写原作品设定

### 质量评估体系

```mermaid
graph LR
    A[质量评估<br/>Quality Scoring] --> B[主线清晰度<br/>主线清晰]
    A --> C[情绪兑现度<br/>情绪兑现]
    A --> D[钩子有效性<br/>钩子有效]
    A --> E[台词质量<br/>台词质量]
    A --> F[落地可行性<br/>落地可行]
    A --> G[创新性<br/>创新性]
    
    B --> H[权重: 20%<br/>主线是否一句话能说清]
    C --> I[权重: 25%<br/>观众情绪价值是否兑现]
    D --> J[权重: 15%<br/>每集钩子是否产生期待]
    E --> K[权重: 20%<br/>对白是否短/准/带动作]
    F --> L[权重: 10%<br/>制作成本是否可控]
    G --> M[权重: 10%<br/>是否避免套路化]
    
    H --> N[综合评分<br/>加权平均]
    I --> N
    J --> N
    K --> N
    L --> N
    M --> N
    
    N --> O{是否达标?}
    O -->|≥ 70分| P[通过<br/>进入审核队列]
    O -->|< 70分| Q[返回修改<br/>定向改进]
    
    style A fill:#FF6B6B,color:#fff
    style N fill:#FFA500,color:#fff
    style P fill:#50C878,color:#fff
    style Q fill:#FFD700,color:#fff
```

### 一致性编辑机制

```mermaid
graph TB
    A[剧本内容] --> B[Continuity Editor<br/>一致性编辑器]
    
    B --> C[人物姓名检查<br/>避免名字变化]
    B --> D[设定一致性<br/>避免设定冲突]
    B --> E[集号校验<br/>避免集数错位]
    B --> F[格式标准化<br/>统一格式规范]
    
    C --> G{发现冲突?}
    D --> G
    E --> G
    F --> G
    
    G -->|有冲突| H[生成修正建议<br/>标注问题位置]
    G -->|无冲突| I[通过一致性检查<br/>进入质量评估]
    
    H --> J[注入修正提示<br/>要求 Agent 修改]
    J --> K[重新生成<br/>定向修正]
    
    style B fill:#FFA500,color:#fff
    style G fill:#00CED1,color:#fff
    style I fill:#50C878,color:#fff
```

### 前端工作台架构

```mermaid
graph TB
    A[ScriptForge 前端工作台] --> B[核心要求表单]
    
    B --> C[受众选择<br/>女频/男频]
    B --> D[类型选择<br/>复仇/甜宠/末世等]
    B --> E[集数设置<br/>总集数+单集时长]
    B --> F[题材设置<br/>情节+年代+金手指]
    B --> G[文风选择<br/>搞笑/虐心/治愈等]
    B --> H[标题结构<br/>生成模式]
    
    A --> I[阶段展示区]
    I --> J[剧本灵感<br/>一句话主线]
    I --> K[分集大纲<br/>每集钩子+反转]
    I --> L[剧本正文<br/>场景+台词+动作]
    
    A --> M[Agent 执行轨迹<br/>多 Agent 工作流]
    M --> N[Requirement Analyst]
    M --> O[RAG Case Agent]
    M --> P[Inspiration Agent]
    M --> Q[Outline Planner]
    M --> R[Script Writer]
    M --> S[Quality Agent]
    
    A --> T[RAG 案例参考<br/>风格来源展示]
    T --> U[相似案例标题]
    T --> V[爽点节奏参考]
    T --> W[钩子方式参考]
    
    A --> X[主编协同区<br/>人工审核]
    X --> Y[通过按钮]
    X --> Z[修改按钮]
    X --> AA[退回按钮]
    
    style A fill:#61DAFB,color:#fff
    style B fill:#4A90E2,color:#fff
    style M fill:#FFA500,color:#fff
    style X fill:#00CED1,color:#fff
```

### 核心组件说明

#### 📋 Requirement Analyst Agent（需求分析师）
**职责**：解析核心要求，生成创作约束

**输出**：
- 受众分析（女频/男频情绪偏好）
- 类型约束（复仇/甜宠/末世等）
- 集数约束（总集数+单集时长）
- 题材约束（情节+年代+金手指）
- 文风约束（搞笑/虐心/治愈）
- 标题结构约束

#### 📚 RAG Case Agent（案例分析师）
**职责**：检索相似案例，学习风格特征

**能力**：
- DOCX 文档解析（真实短剧案例）
- 文本分块和切片（900字符/块）
- BM25 + 向量混合检索
- 风格特征提取（爽点/节奏/钩子）
- 创作方法论生成

**输出**：
- 爽点分布分析
- 节奏设计建议
- 钩子方式参考
- 台词密度控制
- 转场方式建议

#### 💡 Inspiration Agent（灵感生成器）
**职责**：生成剧本灵感和一句话主线

**输出**：
- 剧剧标题（情绪钩子型标题）
- 一句话主线（谁+处境+目标+对抗+兑现）
- 情绪点设计（成就感/关系感/复仇爽感等）
- 开篇爆点（黄金开场设计）
- 创作约束注入

#### 📝 Outline Planner Agent（大纲规划器）
**职责**：生成分集大纲和钩子设计

**输出**：
- 分集大纲（每集钩子+反转）
- 集号标注（第X集）
- 每集目标（情绪兑现点）
- 钩子设计（结尾悬念）
- 反转节点（情节转折）

#### ✍️ Script Writer Agent（正文生成器）
**职责**：生成剧本正文（场景+台词+动作）

**输出**：
- 场景描述（时空背景）
- 人物对话（短/准/带动作）
- 动作指示（表演指导）
- 情绪标注（情绪点触发）
- 集号标识（第X集正文）

#### 🔍 Continuity Editor Agent（一致性编辑器）
**职责**：检查人物、设定、集号一致性

**检查维度**：
- 人物姓名一致性（避免名字变化）
- 设定一致性（避免设定冲突）
- 集号校验（避免集数错位）
- 格式标准化（统一格式规范）

#### 📊 Quality Scoring Agent（质量评估器）
**职责**：6维度质量评分

**评估维度**：
- 主线清晰度（20%）：一句话能否说清主线
- 情绪兑现度（25%）：观众情绪价值是否兑现
- 钩子有效性（15%）：每集钩子是否产生期待
- 台词质量（20%）：对白是否短/准/带动作
- 落地可行性（10%）：制作成本是否可控
- 创新性（10%）：是否避免套路化

**通过标准**：≥ 70分

#### 🔧 Revision Agent（修订器）
**职责**：定向修改，针对性改进

**修改策略**：
- 根据质量评分短板定向修改
- 根据一致性检查结果修正冲突
- 根据主编意见定向调整
- 保持项目上下文连续性

#### 📤 Publisher Agent（发布器）
**职责**：发布候选版本，进入审核队列

**输出**：
- 候选版本标记
- 审核队列状态（awaiting_editor）
- 生成记录保存

#### 👤 Human Editor Agent（主编审核）
**职责**：人工审核，最终决策

**决策选项**：
- **通过**：批准上线
- **修改**：返回修改
- **退回**：退回补充需求

### LangGraph 状态流转

```mermaid
stateDiagram-v2
    [*] --> Requirement_Analyst
    Requirement_Analyst --> RAG_Case_Agent: 需求分析完成
    RAG_Case_Agent --> Inspiration_Agent: 方法论生成完成
    Inspiration_Agent --> Outline_Planner: 灵感生成完成
    Outline_Planner --> Script_Writer: 大纲生成完成
    Script_Writer --> Continuity_Editor: 正文生成完成
    Continuity_Editor --> Quality_Scoring: 一致性检查通过
    
    Quality_Scoring --> Revision: 质量不达标
    Quality_Scoring --> Publisher: 质量达标
    
    Revision --> Inspiration_Agent: 定向修改
    Publisher --> Human_Editor: 进入审核队列
    
    Human_Editor --> Approved: 通过审核
    Human_Editor --> Needs_Revision: 需要修改
    Human_Editor --> Returned: 退回补充
    
    Needs_Revision --> Inspiration_Agent: 返回修改
    Returned --> Requirement_Analyst: 退回重新分析
    
    Approved --> [*]: 项目完成
    
    note right of Requirement_Analyst
        输出: requirement_analysis
        - 受众分析
        - 类型约束
        - 集数约束
    end note
    
    note right of RAG_Case_Agent
        输出: method_guide
        - 爽点分布
        - 节奏设计
        - 钩子方式
    end note
    
    note right of Quality_Scoring
        输出: quality_report
        - 6维度评分
        - 综合分数
        - 改进建议
    end note
```

### 创作方法论约束

**核心方法论规则**：
1. ✅ 创作者视角从自我表达切换为用户需求
2. ✅ 灵感必须有清晰主线（一句话说清）
3. ✅ 黄金开场优先于背景铺陈（第1集第1场困境/冲突/反常）
4. ✅ 节奏是情绪管理（期待/悬念/钩子/释放/升级）
5. ✅ 情绪点可验证（成就感/关系感/复仇爽感/甜感/心疼感/惊奇感/安全感）
6. ✅ 台词短/准/带动作（避免解释型长台词）
7. ✅ 落地性前置（场景/角色/道具/动作戏/合规风险/制作成本可控）
8. ✅ RAG/案例只学习风格，禁止照抄剧情/人名/桥段/台词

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
    A[“核心要求”] --> B[“Requirement Analyst”]
    B --> C[“RAG Case Agent”]
    C --> D[“剧本灵感”]
    D --> E[“分集大纲”]
    E --> F[“剧本正文”]
    F --> G[“主编协同”]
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

1. 这个项目的 RAG 不是”查资料回答”，而是学习真实案例的结构特征，再生成原创内容。
2. LangGraph 把创作流程拆成可观测节点，方便展示每一步 Agent 的职责和产物。
3. 多 Agent 分工符合真实内容生产链路：策划、案例分析、灵感、分集、正文、主编。
4. 人工审核是上线边界，避免模型直接把未审核剧本投入生产。
5. 未配置模型也能跑通测试和演示，配置模型后可切换到真实生成。
