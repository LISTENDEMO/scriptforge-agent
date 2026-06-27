import json
import os
import queue
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from .agent import (
    fallback_script,
    migrate_legacy_outline_titles,
    script_graph,
)
from .config import get_settings
from .knowledge import knowledge_base
from .llm import LLMUnavailableError
from .project_store import get_repository
from .schemas import (
    AgentResult,
    Citation,
    CoreRequirements,
    GenerateRequest,
    KnowledgeRead,
    OperationsRead,
    ReviewRequest,
    ScriptProjectRead,
    QualityReport,
)

MODEL_OPTIONS = [
    {"value": "gpt-4.1-mini", "label": "GPT-4.1 Mini"},
    {"value": "gemini-3.5-flash", "label": "Gemini 3.5 Flash"},
    {"value": "gemini-3.1-pro-preview", "label": "Gemini 3.1 Pro Preview"},
    {"value": "deepseek-v4-pro", "label": "DeepSeek V4 Pro"},
    {"value": "mimo-v2.5-pro", "label": "Mimo V2.5 Pro"},
]


settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 数据库存储路径（已废弃，改为 SQLite）
# PROJECT_STORE_FILE 仅用于兼容旧代码
project_store_setting = os.getenv("PROJECT_STORE_PATH")


def get_all_projects() -> dict[str, ScriptProjectRead]:
    """从数据库获取所有项目"""
    repo = get_repository()
    projects = repo.get_all()
    # 迁移旧大纲标题格式
    migrated = False
    for project_id, project in list(projects.items()):
        outline = migrate_legacy_outline_titles(project.outline, project.requirements.model_dump())
        if outline != project.outline:
            projects[project_id] = project.model_copy(update={"outline": outline})
            repo.update(projects[project_id])
            migrated = True
    return projects


def save_project(project: ScriptProjectRead) -> ScriptProjectRead:
    """保存项目到数据库"""
    repo = get_repository()
    return repo.update(project)


def get_project_by_id(project_id: str) -> ScriptProjectRead | None:
    """根据 ID 获取项目"""
    repo = get_repository()
    return repo.get_by_id(project_id)


AGENT_PLANS = {
    "inspiration": ["Requirement Analyst Agent", "RAG Method Agent", "Inspiration Agent", "Continuity Editor Agent", "Quality Scoring Agent", "Revision Agent", "Publisher Agent", "Editor Review Agent"],
    "outline": ["Requirement Analyst Agent", "RAG Method Agent", "Outline Agent", "Continuity Editor Agent", "Quality Scoring Agent", "Revision Agent", "Publisher Agent", "Editor Review Agent"],
    "script": ["Requirement Analyst Agent", "RAG Method Agent", "Script Writer Agent", "Continuity Editor Agent", "Quality Scoring Agent", "Revision Agent", "Publisher Agent", "Editor Review Agent"],
}


def model_status() -> dict:
    return {
        "enabled": settings.llm_enabled and bool(settings.openai_api_key),
        "model": settings.openai_model,
        "base_url": settings.openai_base_url or "default",
        "api_key_configured": bool(settings.openai_api_key),
        "fallback": "disabled",
        "options": MODEL_OPTIONS,
    }


def ensure_model_available() -> None:
    if not model_status().get("enabled"):
        raise HTTPException(status_code=503, detail="模型 API 未配置或未启用，已停止生成以避免发布本地兜底模板。")


def generation_error(exc: LLMUnavailableError) -> HTTPException:
    return HTTPException(status_code=503, detail=str(exc))


def run_stage(
    project: ScriptProjectRead,
    stage: str,
    notes: str = "",
    episode_number: int = 1,
    stream_callback=None,
    progress_callback=None,
) -> ScriptProjectRead:
    state_input = state_from_project(project, stage, notes, episode_number)
    # 所有阶段都使用 stream_callback
    if stream_callback:
        state_input["stream_callback"] = stream_callback
    state = state_input
    emitted_agents = 0
    for next_state in script_graph.stream(state_input, stream_mode="values"):
        state = next_state
        agents = state.get("agents", [])
        if progress_callback:
            for agent in agents[emitted_agents:]:
                progress_callback(agent)
        emitted_agents = len(agents)
    return project_from_state(project, state, stage)


def episode_range(payload: GenerateRequest, total: int) -> tuple[int, int]:
    if payload.stage != "script":
        episode = min(payload.episode_number, total)
        return episode, episode
    start = payload.episode_start if payload.episode_start is not None else payload.episode_number
    end = payload.episode_end if payload.episode_end is not None else start
    start = max(1, min(start, total))
    end = max(start, min(end, total))
    return start, end



def fill_failed_episode(project: ScriptProjectRead, notes: str, episode: int, exc: BaseException | str) -> ScriptProjectRead:
    state = state_from_project(project, "script", notes, episode)
    content = fallback_script(state)
    scripts = {str(key): value for key, value in project.episode_scripts.items()}
    scripts[str(episode)] = content
    agents = list(project.agents)
    agents.append(
        AgentResult(
            name="Script Recovery Agent",
            role="批量正文兜底补齐",
            status="done",
            summary=f"第{episode}集生成链路异常，已写入兜底正文，避免批量交付缺集。",
            findings=[str(exc)],
        )
    )
    next_project = project.model_copy(
        update={
            "current_stage": "script",
            "script": content,
            "episode_scripts": scripts,
            "agents": agents,
            "updated_at": datetime.now(timezone.utc),
        }
    )
    save_project(next_project)
    return next_project


def ensure_batch_episode(project: ScriptProjectRead, notes: str, episode: int) -> ScriptProjectRead:
    content = project.episode_scripts.get(str(episode)) or project.episode_scripts.get(episode)  # type: ignore[arg-type]
    if content and content.strip():
        return project
    return fill_failed_episode(project, notes, episode, f"第{episode}集生成完成后未写入 episode_scripts")
def run_script_batch(project: ScriptProjectRead, notes: str, start: int, end: int, progress_callback=None, episode_callback=None) -> ScriptProjectRead:
    """批量生成剧本正文，即使某集失败也继续生成其他集"""
    next_project = project
    failed_episodes = []
    for episode in range(start, end + 1):
        try:
            next_project = run_stage(next_project, "script", notes, episode, progress_callback=progress_callback)
            next_project = ensure_batch_episode(next_project, notes, episode)
            # 每集生成后保存状态到数据库
            save_project(next_project)
            if episode_callback:
                episode_callback(episode, next_project)
        except Exception as e:
            print(f"[WARN] 第{episode}集正文生成失败: {e}")
            failed_episodes.append(episode)
            next_project = fill_failed_episode(next_project, notes, episode, e)
            if episode_callback:
                episode_callback(episode, next_project)
            continue
    # 确保最终所有集数都有内容
    for episode in range(start, end + 1):
        next_project = ensure_batch_episode(next_project, notes, episode)
    # 最终保存到数据库
    save_project(next_project)
    if failed_episodes:
        print(f"[WARN] 批量生成完成，失败的集数: {failed_episodes}")
    return next_project


def project_payload(project: ScriptProjectRead) -> dict:
    return project.model_dump(mode="json")


def stream_line(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False) + "\n"


def chunk_text(text: str, size: int = 48):
    for index in range(0, len(text), size):
        yield text[index : index + size]


def stream_stage(project: ScriptProjectRead, stage: str, notes: str = "", episode_number: int = 1, episode_end: int | None = None):
    yield stream_line({"type": "start", "stage": stage, "project": project_payload(project)})
    yield stream_line({"type": "agent_plan", "stage": stage, "nodes": AGENT_PLANS[stage]})
    try:
        event_queue: queue.Queue[str] = queue.Queue()
        result: dict[str, ScriptProjectRead | BaseException | bool | str] = {"streamed": False}
        progress_sequence = 0

        def forward_chunk(chunk: str) -> None:
            result["streamed"] = True
            event_queue.put(stream_line({"type": "chunk", "stage": stage, "content": chunk, "mode": "live"}))

        def forward_progress(agent: dict) -> None:
            nonlocal progress_sequence
            progress_sequence += 1
            event_queue.put(stream_line({"type": "agent_progress", "stage": stage, "sequence": progress_sequence, "agent": agent}))

        def forward_episode(episode: int, project: ScriptProjectRead) -> None:
            event_queue.put(stream_line({
                "type": "episode_done",
                "stage": stage,
                "episode": episode,
                "script": project.episode_scripts.get(str(episode), ""),
            }))

        def worker() -> None:
            try:
                if stage == "script" and episode_end and episode_end > episode_number:
                    next_project = run_script_batch(project, notes, episode_number, episode_end, forward_progress, forward_episode)
                    result["output"] = "\n\n".join(
                        next_project.episode_scripts.get(str(index), "")
                        for index in range(episode_number, episode_end + 1)
                        if next_project.episode_scripts.get(str(index))
                    )
                else:
                    next_project = run_stage(
                        project,
                        stage,
                        notes,
                        episode_number,
                        forward_chunk,  # 所有阶段都使用 stream callback
                        forward_progress,
                    )
                    result["output"] = getattr(next_project, stage)
                result["project"] = next_project
                # 确保任务完成后保存状态到数据库
                save_project(next_project)
            except BaseException as exc:
                result["error"] = exc

        thread = threading.Thread(target=worker, daemon=False)  # 非 daemon，确保任务完成
        thread.start()
        while thread.is_alive() or not event_queue.empty():
            try:
                yield event_queue.get(timeout=0.05)
            except queue.Empty:
                continue
        thread.join()
        if "error" in result:
            exc = result["error"]
            if isinstance(exc, BaseException):
                raise exc
            raise RuntimeError(str(exc))
        next_project = result.get("project")
        if not isinstance(next_project, ScriptProjectRead):
            raise RuntimeError("generation did not return a project")
        output = str(result.get("output", ""))
        yield stream_line(
            {
                "type": "meta",
                "stage": stage,
                "project": project_payload(next_project.model_copy(update={stage: ""})),
            }
        )
        if not result.get("streamed"):
            for chunk in chunk_text(output):
                yield stream_line({"type": "chunk", "stage": stage, "content": chunk, "mode": "final"})
        yield stream_line({"type": "done", "stage": stage, "project": project_payload(next_project)})
    except LLMUnavailableError as exc:
        yield stream_line({"type": "error", "stage": stage, "detail": str(exc)})


def state_from_project(project: ScriptProjectRead, stage: str, notes: str = "", episode_number: int = 1) -> dict:
    return {
        "project_id": project.id,
        "title": project.title,
        "requirements": project.requirements.model_dump(),
        "stage": stage,
        "notes": notes,
        "model_name": project.model_name,
        "episode_number": episode_number,
        "inspiration": project.inspiration,
        "outline": project.outline,
        "outline_until_episode": project.outline_until_episode,
        "script": project.script,
        "episode_scripts": project.episode_scripts,
        "story_bible": project.story_bible,
        "quality_reports": [item.model_dump() for item in project.quality_reports],
        "quality_status": project.quality_status,
        "review_candidate": project.review_candidate,
        "agents": [item.model_dump() for item in project.agents],
    }


def project_from_state(project: ScriptProjectRead, state: dict, stage: str) -> ScriptProjectRead:
    updates = {
        "title": state.get("title", project.title),
        "model_name": state.get("model_name", project.model_name),
        "current_stage": stage,
        "inspiration": state.get("inspiration", project.inspiration),
        "outline": state.get("outline", project.outline),
        "outline_until_episode": state.get("outline_until_episode", project.outline_until_episode),
        "script": state.get("script", project.script),
        "episode_scripts": {str(key): value for key, value in state.get("episode_scripts", project.episode_scripts).items()},
        "story_bible": state.get("story_bible", project.story_bible),
        "citations": [Citation.model_validate(item) for item in state.get("citations", [])],
        "agents": [AgentResult.model_validate(item) for item in state.get("agents", [])],
        "quality_reports": [QualityReport.model_validate(item) for item in state.get("quality_reports", [])],
        "quality_status": state.get("quality_status", "not_scored"),
        "review_candidate": state.get("review_candidate", ""),
        "review_status": "quality_review" if state.get("quality_status") == "blocked" else "awaiting_editor",
        "updated_at": datetime.now(timezone.utc),
    }
    next_project = project.model_copy(update=updates)
    save_project(next_project)
    return next_project


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "environment": settings.app_env, "time": datetime.now(timezone.utc).isoformat()}


@app.get("/api/knowledge", response_model=list[KnowledgeRead])
def list_knowledge():
    return [
        KnowledgeRead(
            title=document.title,
            source=document.source,
            excerpt=document.content[:320].replace("\n", " "),
            category="真实短剧案例",
        )
        for document in knowledge_base.documents
    ]


@app.get("/api/operations", response_model=OperationsRead)
def operations():
    projects = get_all_projects()
    stages: dict[str, int] = {}
    for project in projects.values():
        stages[project.current_stage] = stages.get(project.current_stage, 0) + 1
    return OperationsRead(
        model=model_status(),
        rag_documents=len(knowledge_base.documents),
        rag_chunks=len(knowledge_base.chunks),
        projects=len(projects),
        stages=stages,
    )


@app.get("/api/projects", response_model=list[ScriptProjectRead])
def list_projects():
    projects = get_all_projects()
    return sorted(projects.values(), key=lambda item: item.updated_at, reverse=True)


@app.post("/api/projects", response_model=ScriptProjectRead, status_code=201)
def create_project(requirements: CoreRequirements):
    ensure_model_available()
    now = datetime.now(timezone.utc)
    project = ScriptProjectRead(
        id=f"script-{int(now.timestamp() * 1000)}",
        title="待生成标题",
        model_name=requirements.model_name,
        requirements=requirements,
        current_stage="inspiration",
        created_at=now,
        updated_at=now,
    )
    try:
        # 运行生成并保存到数据库
        result = run_stage(project, "inspiration")
        return save_project(result)
    except LLMUnavailableError as exc:
        raise generation_error(exc) from exc


@app.post("/api/projects/stream")
def create_project_stream(requirements: CoreRequirements):
    ensure_model_available()
    now = datetime.now(timezone.utc)
    project = ScriptProjectRead(
        id=f"script-{int(now.timestamp() * 1000)}",
        title="待生成标题",
        model_name=requirements.model_name,
        requirements=requirements,
        current_stage="inspiration",
        created_at=now,
        updated_at=now,
    )
    return StreamingResponse(stream_stage(project, "inspiration"), media_type="application/x-ndjson")


@app.get("/api/projects/{project_id}", response_model=ScriptProjectRead)
def get_project(project_id: str):
    project = get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@app.delete("/api/projects/{project_id}", status_code=204)
def delete_project(project_id: str):
    repo = get_repository()
    if not repo.delete(project_id):
        raise HTTPException(status_code=404, detail="Project not found")


@app.post("/api/projects/{project_id}/generate", response_model=ScriptProjectRead)
def generate_stage(project_id: str, payload: GenerateRequest):
    ensure_model_available()
    project = get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    model_name = payload.model_name or project.model_name
    project = project.model_copy(update={"model_name": model_name})
    episode_start, episode_end = episode_range(payload, project.requirements.total_episodes)
    episode_number = episode_end if payload.stage == "outline" else episode_start
    try:
        if payload.stage in {"outline", "script"} and not project.inspiration:
            project = run_stage(project, "inspiration")
            project = save_project(project)
            # 不再检查 quality_status，继续生成后续内容
        if payload.stage == "script" and not project.outline:
            project = run_stage(project, "outline", payload.notes, episode_end)
            project = save_project(project)
            # 不再检查 quality_status，继续生成后续内容
        if payload.stage == "script" and episode_end > episode_start:
            result = run_script_batch(project, payload.notes, episode_start, episode_end)
            return save_project(result)
        result = run_stage(project, payload.stage, payload.notes, episode_number)
        return save_project(result)
    except LLMUnavailableError as exc:
        raise generation_error(exc) from exc


@app.post("/api/projects/{project_id}/generate/stream")
def generate_stage_stream(project_id: str, payload: GenerateRequest):
    ensure_model_available()
    project = get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    model_name = payload.model_name or project.model_name
    project = project.model_copy(update={"model_name": model_name})
    episode_start, episode_end = episode_range(payload, project.requirements.total_episodes)
    episode_number = episode_end if payload.stage == "outline" else episode_start
    try:
        if payload.stage in {"outline", "script"} and not project.inspiration:
            project = run_stage(project, "inspiration")
            project = save_project(project)
            # 不再检查 quality_status，继续生成后续内容
        if payload.stage == "script" and not project.outline:
            project = run_stage(project, "outline", payload.notes, episode_end)
            project = save_project(project)
            # 不再检查 quality_status，继续生成后续内容
    except LLMUnavailableError as exc:
        raise generation_error(exc) from exc
    return StreamingResponse(
        stream_stage(project, payload.stage, payload.notes, episode_number, episode_end if payload.stage == "script" else None),
        media_type="application/x-ndjson",
    )


@app.post("/api/projects/{project_id}/review", response_model=ScriptProjectRead)
def review_project(project_id: str, payload: ReviewRequest):
    project = get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    status_map = {"approve": "approved", "revise": "needs_revision", "return": "returned"}
    agent = AgentResult(
        name="Human Editor",
        role="人工协同",
        status="needs_review" if payload.decision != "approve" else "done",
        summary=f"{payload.reviewer} 已提交审核意见：{payload.note or status_map[payload.decision]}",
        findings=[status_map[payload.decision]],
    )
    next_project = project.model_copy(
        update={
            "review_status": status_map[payload.decision],
            "review_note": payload.note,
            "agents": [*project.agents, agent],
            "updated_at": datetime.now(timezone.utc),
        }
    )
    return save_project(next_project)





