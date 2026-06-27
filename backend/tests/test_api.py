import os
import json
from datetime import datetime, timezone

os.environ["LLM_ENABLED"] = "false"
os.environ["PROJECT_STORE_PATH"] = "disabled"

from fastapi.testclient import TestClient

from app.schemas import CoreRequirements, ScriptProjectRead
from app.main import PROJECTS, app
from app import main as main_module
from app import agent as agent_module


def sample_requirements() -> dict:
    return {
        "audience": "女频",
        "script_type": "短剧",
        "total_episodes": 60,
        "act1_episodes": 10,
        "act2_episodes": 30,
        "duration_minutes": 1,
        "word_count": "450-800字",
        "format": "标准格式",
        "style": "暗黑现实",
        "era": "古代",
        "theme": "末世",
        "has_golden_finger": False,
        "golden_finger_type": "无",
        "title_structure": "情绪牵引 + 反差钩子",
        "heroine": "沉默、冷静、擅长人心博弈",
        "hero": "",
        "villain": "掌权者、伪善者、旧秩序维护者",
        "core_text": "标题：《她啃树皮的时候，你们在煮肉》。围绕饥荒、权力碾压、家族背叛、沉默反击写一个强情绪短剧。",
        "extra_requirements": "RAG 只学习爽点、节奏设计和台词密度，不照搬原案例剧情。",
    }


def install_fake_llm(monkeypatch):
    def fake_generate(system: str, user: str, model_name: str | None = None) -> str:
        if "质量评分 Agent" in system:
            return json.dumps(
                {
                    "dimensions": {
                        "requirement_fit": 1.5,
                        "pacing_hooks": 2.0,
                        "character_logic": 1.5,
                        "global_continuity": 1.5,
                        "emotion_conflict": 1.5,
                        "filmability": 1.0,
                        "originality_rag": 1.0,
                    },
                    "local_score": 9.6,
                    "global_score": 9.4,
                    "evidence": ["按当前需求生成了具体标题、实名人物和可拍摄动作。"],
                    "issues": [],
                    "rewrite_instructions": [],
                },
                ensure_ascii=False,
            )
        if "短剧策划总编" in system:
            return (
                "标题：《她啃树皮的时候你们在煮肉》\n\n"
                "【人物姓名表】\n女主姓名：沈知意；男主姓名：周叙白；反派姓名：容若瑶\n"
                "【设定核心】沈知意在末世废土中被家族抛弃，凭信息差和人心博弈建立新秩序。\n"
                "【主线一句话】沈知意从被牺牲者变成规则制定者。\n【黄金开场】她被推下马车。\n"
                "【节奏与剧情详解】第1至10集破局，第11至30集升级，第31至60集终局。\n"
                "【卡点设计】一卡公开反杀，二卡改写阵营。\n【卖点提炼】末世、复仇、强反转。\n【创作校验】不照搬案例。"
            )
        if "分集大纲统筹" in system:
            target = 1
            match = __import__("re").search(r"第(\d+)集至第(\d+)集", user)
            if match:
                target = int(match.group(2))
            return "\n\n".join(
                [
                    (
                        f"第{index}集 沈知意第{index}次反击\n"
                        "主要出场人物：沈知意、周叙白\n"
                        "剧情细纲：\n"
                        "1. [荒路] 沈知意发现对手留下的线索。\n"
                        "2. [营地] 周叙白用真实姓名与她交换情报。\n"
                        "3. [火堆] 沈知意让线索反噬容若瑶。\n"
                        "结尾钩子：沈知意拿到下一处营地的坐标。"
                    )
                    for index in range(1, target + 1)
                ]
            )
        if "正文编剧" in system:
            match = __import__("re").search(r"生成第(\d+)集正文", user)
            episode = int(match.group(1)) if match else 1
            return (
                f"第{episode}集\n"
                f"{episode}-1 荒路 夜 外\n"
                "人物：沈知意、周叙白\n"
                "△沈知意把碎石藏进袖口，盯住远处火光。\n"
                "沈知意：想活，就先别相信他们给的路。\n"
                "周叙白：我只相信你刚才留下的证据。\n"
            )
        raise AssertionError(f"unexpected prompt: {system[:80]}")

    def fake_stream(system: str, user: str, model_name: str | None = None):
        text = fake_generate(system, user, model_name)
        for index in range(0, len(text), 32):
            yield text[index : index + 32]

    monkeypatch.setattr(agent_module, "generate_with_llm", fake_generate)
    monkeypatch.setattr(agent_module, "stream_with_llm", fake_stream)
    monkeypatch.setattr(main_module, "model_status", lambda: {"enabled": True, "api_key_configured": True})


def test_create_project_without_model_returns_503_instead_of_local_fallback():
    PROJECTS.clear()
    with TestClient(app) as client:
        response = client.post("/api/projects", json=sample_requirements())

    assert response.status_code == 503
    assert "模型 API" in response.json()["detail"]
    assert PROJECTS == {}


def test_knowledge_loads_real_script_cases():
    with TestClient(app) as client:
        response = client.get("/api/knowledge")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) >= 20
    assert all(item["category"] == "真实短剧案例" for item in payload)
    assert any(item["source"].endswith(".docx") for item in payload)


def test_create_project_runs_langgraph_rag_and_inspiration(monkeypatch):
    install_fake_llm(monkeypatch)
    PROJECTS.clear()
    with TestClient(app) as client:
        response = client.post("/api/projects", json=sample_requirements())

    assert response.status_code == 201
    payload = response.json()
    assert payload["current_stage"] == "inspiration"
    assert "设定核心" in payload["inspiration"]
    assert payload["citations"]
    assert payload["citations"][0]["retrieval"] == "script_case_hybrid_vector_bm25"
    assert any(agent["name"] == "RAG Method Agent" for agent in payload["agents"])
    assert any(agent["name"] == "Inspiration Agent" for agent in payload["agents"])
    assert any(agent["name"] == "Quality Scoring Agent" for agent in payload["agents"])
    assert payload["quality_status"] == "passed"
    assert payload["quality_reports"][-1]["total_score"] > 8.5



def test_generate_outline_to_sixty_always_contains_every_episode(monkeypatch):
    install_fake_llm(monkeypatch)
    PROJECTS.clear()
    with TestClient(app) as client:
        created = client.post("/api/projects", json=sample_requirements()).json()
        project_id = created["id"]

        response = client.post(
            f"/api/projects/{project_id}/generate",
            json={"stage": "outline", "notes": "一次生成完整大纲", "episode_number": 60},
        )

    assert response.status_code == 200
    payload = response.json()
    numbers = agent_module.episode_numbers(payload["outline"])
    assert numbers == list(range(1, 61))
    assert payload["outline_until_episode"] == 60
def test_generate_outline_and_script_from_same_project_context(monkeypatch):
    install_fake_llm(monkeypatch)
    PROJECTS.clear()
    with TestClient(app) as client:
        created = client.post("/api/projects", json=sample_requirements()).json()
        project_id = created["id"]

        outline = client.post(
            f"/api/projects/{project_id}/generate",
            json={"stage": "outline", "notes": "加强第 10 集钩子", "episode_number": 10},
        )
        script = client.post(
            f"/api/projects/{project_id}/generate",
            json={"stage": "script", "notes": "台词更短促，反转落在结尾", "episode_number": 2},
        )

    assert outline.status_code == 200
    assert outline.json()["outline_until_episode"] == 10
    assert "第1集" in outline.json()["outline"]
    assert "第10集" in outline.json()["outline"]
    assert script.status_code == 200
    script_payload = script.json()
    assert script_payload["current_stage"] == "script"
    assert "第2集" in script_payload["script"]
    assert "2" in script_payload["episode_scripts"]
    assert "2-1 " in script_payload["script"]
    assert "人物：" in script_payload["script"]
    assert "△" in script_payload["script"]
    assert any(agent["name"] == "Script Writer Agent" for agent in script_payload["agents"])


def test_generate_script_batch_preserves_each_episode(monkeypatch):
    install_fake_llm(monkeypatch)
    PROJECTS.clear()
    with TestClient(app) as client:
        created = client.post("/api/projects", json=sample_requirements()).json()
        project_id = created["id"]

        response = client.post(
            f"/api/projects/{project_id}/generate",
            json={"stage": "script", "notes": "连续生成三集", "episode_start": 1, "episode_end": 3},
        )

    assert response.status_code == 200
    payload = response.json()
    assert sorted(int(key) for key in payload["episode_scripts"]) == [1, 2, 3]
    assert "第1集" in payload["episode_scripts"]["1"]
    assert "第2集" in payload["episode_scripts"]["2"]
    assert "第3集" in payload["episode_scripts"]["3"]
    assert payload["script"].startswith("第3集")



def test_generate_script_batch_fills_failed_episodes_with_fallback(monkeypatch):
    install_fake_llm(monkeypatch)
    PROJECTS.clear()
    original_run_stage = main_module.run_stage

    def flaky_run_stage(project, stage, notes="", episode_number=1, stream_callback=None, progress_callback=None):
        if stage == "script" and episode_number == 2:
            raise RuntimeError("quality scorer timeout")
        return original_run_stage(project, stage, notes, episode_number, stream_callback, progress_callback)

    monkeypatch.setattr(main_module, "run_stage", flaky_run_stage)

    with TestClient(app) as client:
        created = client.post("/api/projects", json=sample_requirements()).json()
        project_id = created["id"]

        response = client.post(
            f"/api/projects/{project_id}/generate",
            json={"stage": "script", "notes": "连续生成三集", "episode_start": 1, "episode_end": 3},
        )

    assert response.status_code == 200
    payload = response.json()
    assert sorted(int(key) for key in payload["episode_scripts"]) == [1, 2, 3]
    assert "第2集" in payload["episode_scripts"]["2"]
    assert "2-1 " in payload["episode_scripts"]["2"]
    recovery_agents = [agent for agent in payload["agents"] if agent["name"] == "Script Recovery Agent"]
    assert recovery_agents
    assert any("quality scorer timeout" in finding for agent in recovery_agents for finding in agent["findings"])
def test_project_history_list_get_and_delete_services(monkeypatch):
    install_fake_llm(monkeypatch)
    PROJECTS.clear()
    with TestClient(app) as client:
        created = client.post("/api/projects", json=sample_requirements()).json()
        project_id = created["id"]

        listed = client.get("/api/projects")
        fetched = client.get(f"/api/projects/{project_id}")
        deleted = client.delete(f"/api/projects/{project_id}")
        listed_after_delete = client.get("/api/projects")

    assert listed.status_code == 200
    assert listed.json()[0]["id"] == project_id
    assert listed.json()[0]["title"] == created["title"]
    assert fetched.status_code == 200
    assert fetched.json()["id"] == project_id
    assert deleted.status_code == 204
    assert listed_after_delete.status_code == 200
    assert listed_after_delete.json() == []


def test_review_project_adds_human_editor_gate(monkeypatch):
    install_fake_llm(monkeypatch)
    PROJECTS.clear()
    with TestClient(app) as client:
        created = client.post("/api/projects", json=sample_requirements()).json()
        response = client.post(
            f"/api/projects/{created['id']}/review",
            json={"decision": "revise", "reviewer": "主编", "note": "第 3 集需要提前埋反转。"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["review_status"] == "needs_revision"
    assert payload["review_note"] == "第 3 集需要提前埋反转。"
    assert payload["agents"][-1]["name"] == "Human Editor"


def test_outline_stream_stage_forwards_live_chunks_before_done(monkeypatch):
    now = datetime.now(timezone.utc)
    project = ScriptProjectRead(
        id="stream-outline-test",
        title="待生成标题",
        requirements=CoreRequirements(**sample_requirements()),
        current_stage="inspiration",
        inspiration="设定核心：女主复仇。",
        created_at=now,
        updated_at=now,
    )

    def fake_run_stage(
        project,
        stage,
        notes="",
        episode_number=1,
        stream_callback=None,
        progress_callback=None,
    ):
        assert stage == "outline"
        assert stream_callback is not None
        assert progress_callback is not None
        progress_callback(
            {
                "name": "Outline Agent",
                "role": "分集大纲生成",
                "status": "done",
                "summary": "已生成首集大纲。",
                "findings": [],
            }
        )
        stream_callback("第1集 宴会苏醒\n")
        stream_callback("主要出场人物：林晚棠、周叙白\n")
        return project.model_copy(
            update={
                "current_stage": "outline",
                "outline": "第1集 宴会苏醒\n主要出场人物：林晚棠、周叙白",
                "outline_until_episode": 1,
            }
        )

    monkeypatch.setattr(main_module, "run_stage", fake_run_stage)

    events = [json.loads(line) for line in main_module.stream_stage(project, "outline", episode_number=1)]

    event_types = [event["type"] for event in events]
    assert event_types[1] == "agent_plan"
    assert event_types.index("agent_progress") < event_types.index("done")
    assert event_types.index("chunk") < event_types.index("done")
    progress = next(event for event in events if event["type"] == "agent_progress")
    assert progress["agent"]["name"] == "Outline Agent"
    chunks = [event for event in events if event["type"] == "chunk"]
    assert all(event["mode"] == "live" for event in chunks)
    assert "".join(event["content"] for event in chunks).startswith("第1集 宴会苏醒")




