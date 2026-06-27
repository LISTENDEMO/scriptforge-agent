from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


GenerationStage = Literal["inspiration", "outline", "script"]
ModelName = Literal[
    "gpt-4.1-mini",
    "gemini-3.5-flash",
    "gemini-3.1-pro-preview",
    "deepseek-v4-pro",
    "mimo-v2.5-pro",
]


class CoreRequirements(BaseModel):
    audience: Literal["女频", "男频"] = "女频"
    script_type: Literal["短剧", "漫剧", "动态漫"] = "短剧"
    total_episodes: int = Field(default=60, ge=1, le=120)
    act1_episodes: int = Field(default=10, ge=1, le=40)
    act2_episodes: int = Field(default=30, ge=1, le=80)
    duration_minutes: int = Field(default=1, ge=1, le=10)
    word_count: str = "450-800字"
    format: str = "标准格式"
    custom_format: str = Field(default="", max_length=500)  # 自定义格式内容
    style: str = "暗黑现实"
    era: str = "古代"
    theme: str = "末世"
    emotion: str = "复仇"
    time_background: str = "末世废土"
    has_golden_finger: bool = False
    golden_finger_type: str = "无"
    title_structure: str = "情绪牵引 + 反差钩子"
    heroine: str = "沉默、冷静、擅长人心博弈"
    heroine_job: str = ""
    hero: str = ""
    hero_job: str = ""
    villain: str = "掌权者、伪善者、旧秩序维护者"
    core_text: str = Field(default="", max_length=8000)
    extra_requirements: str = Field(default="", max_length=3000)
    model_name: ModelName = "gpt-4.1-mini"


class GenerateRequest(BaseModel):
    stage: GenerationStage
    notes: str = Field(default="", max_length=3000)
    episode_number: int = Field(default=1, ge=1, le=120)
    episode_start: int | None = Field(default=None, ge=1, le=120)
    episode_end: int | None = Field(default=None, ge=1, le=120)
    model_name: ModelName | None = None

    @model_validator(mode='after')
    def validate_episode_range(self):
        if self.episode_start is not None and self.episode_end is not None:
            if self.episode_start > self.episode_end:
                raise ValueError('episode_start must be less than or equal to episode_end')
        return self


class ReviewRequest(BaseModel):
    decision: Literal["approve", "revise", "return"] = "approve"
    reviewer: str = Field(default="主编", min_length=1, max_length=80)
    note: str = Field(default="", max_length=2000)


class Citation(BaseModel):
    title: str
    source: str
    excerpt: str
    score: float
    chunk_id: str
    retrieval: str


class AgentResult(BaseModel):
    name: str
    role: str
    status: Literal["done", "skipped", "needs_review"]
    summary: str
    findings: list[str] = Field(default_factory=list)


class QualityReport(BaseModel):
    stage: GenerationStage
    total_score: float = Field(ge=0, le=10)
    local_score: float = Field(ge=0, le=10)
    global_score: float = Field(ge=0, le=10)
    dimensions: dict[str, float] = Field(default_factory=dict)
    evidence: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    rewrite_instructions: list[str] = Field(default_factory=list)
    attempt: int = Field(default=1, ge=1, le=3)
    passed: bool = False


class KnowledgeRead(BaseModel):
    title: str
    source: str
    excerpt: str
    category: str


class ScriptProjectRead(BaseModel):
    id: str
    title: str
    model_name: ModelName = "gpt-4.1-mini"
    requirements: CoreRequirements
    current_stage: GenerationStage
    inspiration: str = ""
    outline: str = ""
    outline_until_episode: int = 0
    script: str = ""
    episode_scripts: dict[str, str] = Field(default_factory=dict)
    story_bible: str = ""
    citations: list[Citation] = Field(default_factory=list)
    agents: list[AgentResult] = Field(default_factory=list)
    quality_reports: list[QualityReport] = Field(default_factory=list)
    quality_status: Literal["not_scored", "passed", "blocked"] = "not_scored"
    review_candidate: str = ""
    review_status: str = "draft"
    review_note: str = ""
    created_at: datetime
    updated_at: datetime


class OperationsRead(BaseModel):
    model: dict
    rag_documents: int
    rag_chunks: int
    projects: int
    stages: dict[str, int]
