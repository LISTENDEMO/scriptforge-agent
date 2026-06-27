"""项目存储层 - SQLite 数据库实现"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from .database import SessionLocal, init_db, ProjectModel
from .schemas import ScriptProjectRead


class ProjectRepository:
    """项目数据仓库"""

    def __init__(self):
        # 初始化数据库
        init_db()
        # 检查是否需要从 JSON 文件迁移数据
        self._migrate_from_json_if_needed()

    def _migrate_from_json_if_needed(self) -> None:
        """如果存在 projects.json，迁移到数据库"""
        json_path = Path(__file__).resolve().parents[2] / "data" / "projects.json"
        if not json_path.exists():
            return

        # 检查数据库是否已有数据
        db = SessionLocal()
        try:
            existing_count = db.query(ProjectModel).count()
            if existing_count > 0:
                print(f"[INFO] 数据库已有 {existing_count} 条记录，跳过迁移")
                return

            # 从 JSON 文件读取数据
            payload = json.loads(json_path.read_text(encoding="utf-8-sig"))
            if not payload:
                return

            # 批量插入数据库
            for item in payload:
                project = ScriptProjectRead.model_validate(item)
                db.add(ProjectModel.from_pydantic(project))

            db.commit()
            print(f"[INFO] 已从 {json_path} 迁移 {len(payload)} 条记录到数据库")

            # 保留 JSON 文件作为备份（重命名）
            backup_path = json_path.with_suffix(".json.migrated")
            json_path.rename(backup_path)
            print(f"[INFO] JSON 文件已备份为 {backup_path}")

        except Exception as e:
            print(f"[WARN] 数据迁移失败: {e}")
            db.rollback()
        finally:
            db.close()

    def get_all(self) -> dict[str, ScriptProjectRead]:
        """获取所有项目"""
        db = SessionLocal()
        try:
            projects = db.query(ProjectModel).all()
            return {p.id: p.to_pydantic() for p in projects}
        finally:
            db.close()

    def get_by_id(self, project_id: str) -> Optional[ScriptProjectRead]:
        """根据 ID 获取项目"""
        db = SessionLocal()
        try:
            project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
            return project.to_pydantic() if project else None
        finally:
            db.close()

    def create(self, project: ScriptProjectRead) -> ScriptProjectRead:
        """创建新项目"""
        db = SessionLocal()
        try:
            db_model = ProjectModel.from_pydantic(project)
            db.add(db_model)
            db.commit()
            db.refresh(db_model)
            return db_model.to_pydantic()
        finally:
            db.close()

    def update(self, project: ScriptProjectRead) -> ScriptProjectRead:
        """更新项目"""
        db = SessionLocal()
        try:
            db_model = db.query(ProjectModel).filter(ProjectModel.id == project.id).first()
            if not db_model:
                # 如果不存在，创建新记录
                db_model = ProjectModel.from_pydantic(project)
                db.add(db_model)
            else:
                db_model.update_from_pydantic(project)
            db.commit()
            db.refresh(db_model)
            return db_model.to_pydantic()
        finally:
            db.close()

    def delete(self, project_id: str) -> bool:
        """删除项目"""
        db = SessionLocal()
        try:
            db_model = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
            if not db_model:
                return False
            db.delete(db_model)
            db.commit()
            return True
        finally:
            db.close()

    def count(self) -> int:
        """获取项目总数"""
        db = SessionLocal()
        try:
            return db.query(ProjectModel).count()
        finally:
            db.close()


# 全局仓库实例
repository: Optional[ProjectRepository] = None


def get_repository() -> ProjectRepository:
    """获取仓库实例"""
    global repository
    if repository is None:
        repository = ProjectRepository()
    return repository


# 保持与旧接口兼容的函数
def load_projects(path: Path) -> dict[str, ScriptProjectRead]:
    """加载所有项目（兼容旧接口）"""
    return get_repository().get_all()


def save_projects(path: Path, projects: dict[str, ScriptProjectRead]) -> None:
    """保存所有项目（兼容旧接口）"""
    repo = get_repository()
    # 更新所有项目
    for project in projects.values():
        repo.update(project)
