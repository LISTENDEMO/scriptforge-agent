"""SQLite 数据库配置和 ORM 模型"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import JSON, Column, DateTime, Integer, String, Text, create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# 数据库路径配置
DATABASE_PATH = os.environ.get(
    "DATABASE_PATH",
    str(Path(__file__).resolve().parents[2] / "data" / "script_projects.db")
)
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

# 确保 data 目录存在
Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)


class Base(DeclarativeBase):
    """SQLAlchemy 基类"""
    pass


class ProjectModel(Base):
    """剧本项目数据库模型"""
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True)
    title = Column(String(200), nullable=False)
    model_name = Column(String(50), nullable=False, default="gpt-4.1-mini")
    requirements = Column(JSON, nullable=False, default=dict)
    current_stage = Column(String(20), nullable=False, default="inspiration")
    inspiration = Column(Text, nullable=False, default="")
    outline = Column(Text, nullable=False, default="")
    outline_until_episode = Column(Integer, nullable=False, default=0)
    script = Column(Text, nullable=False, default="")
    episode_scripts = Column(JSON, nullable=False, default=dict)
    story_bible = Column(Text, nullable=False, default="")
    citations = Column(JSON, nullable=False, default=list)
    agents = Column(JSON, nullable=False, default=list)
    quality_reports = Column(JSON, nullable=False, default=list)
    quality_status = Column(String(20), nullable=False, default="not_scored")
    review_candidate = Column(Text, nullable=False, default="")
    review_status = Column(String(20), nullable=False, default="draft")
    review_note = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_pydantic(self) -> "ScriptProjectRead":
        """转换为 Pydantic 模型"""
        from .schemas import (
            AgentResult,
            Citation,
            CoreRequirements,
            QualityReport,
            ScriptProjectRead,
        )

        return ScriptProjectRead(
            id=self.id,
            title=self.title,
            model_name=self.model_name,
            requirements=CoreRequirements.model_validate(self.requirements),
            current_stage=self.current_stage,
            inspiration=self.inspiration,
            outline=self.outline,
            outline_until_episode=self.outline_until_episode,
            script=self.script,
            episode_scripts=self.episode_scripts or {},
            story_bible=self.story_bible,
            citations=[Citation.model_validate(c) for c in (self.citations or [])],
            agents=[AgentResult.model_validate(a) for a in (self.agents or [])],
            quality_reports=[QualityReport.model_validate(q) for q in (self.quality_reports or [])],
            quality_status=self.quality_status,
            review_candidate=self.review_candidate,
            review_status=self.review_status,
            review_note=self.review_note,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_pydantic(cls, project: "ScriptProjectRead") -> "ProjectModel":
        """从 Pydantic 模型创建数据库模型"""
        return cls(
            id=project.id,
            title=project.title,
            model_name=project.model_name,
            requirements=project.requirements.model_dump(mode="json"),
            current_stage=project.current_stage,
            inspiration=project.inspiration,
            outline=project.outline,
            outline_until_episode=project.outline_until_episode,
            script=project.script,
            episode_scripts=project.episode_scripts,
            story_bible=project.story_bible,
            citations=[c.model_dump(mode="json") for c in project.citations],
            agents=[a.model_dump(mode="json") for a in project.agents],
            quality_reports=[q.model_dump(mode="json") for q in project.quality_reports],
            quality_status=project.quality_status,
            review_candidate=project.review_candidate,
            review_status=project.review_status,
            review_note=project.review_note,
            created_at=project.created_at,
            updated_at=project.updated_at,
        )

    def update_from_pydantic(self, project: "ScriptProjectRead") -> None:
        """从 Pydantic 模型更新数据库模型"""
        self.title = project.title
        self.model_name = project.model_name
        self.requirements = project.requirements.model_dump(mode="json")
        self.current_stage = project.current_stage
        self.inspiration = project.inspiration
        self.outline = project.outline
        self.outline_until_episode = project.outline_until_episode
        self.script = project.script
        self.episode_scripts = project.episode_scripts
        self.story_bible = project.story_bible
        self.citations = [c.model_dump(mode="json") for c in project.citations]
        self.agents = [a.model_dump(mode="json") for a in project.agents]
        self.quality_reports = [q.model_dump(mode="json") for q in project.quality_reports]
        self.quality_status = project.quality_status
        self.review_candidate = project.review_candidate
        self.review_status = project.review_status
        self.review_note = project.review_note
        self.updated_at = datetime.utcnow()


# 创建数据库引擎
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # SQLite 需要
    echo=False,  # 不打印 SQL
)

# 启用 SQLite 外键约束
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """初始化数据库，创建所有表"""
    Base.metadata.create_all(bind=engine)


def get_db():
    """获取数据库会话（用于 FastAPI 依赖注入）"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()