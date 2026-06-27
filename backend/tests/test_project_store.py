from datetime import datetime, timezone

from app.project_store import load_projects, save_projects
from app.schemas import CoreRequirements, ScriptProjectRead


def test_project_store_round_trip_preserves_distinct_projects(tmp_path):
    now = datetime.now(timezone.utc)
    requirements = CoreRequirements()
    projects = {
        "one": ScriptProjectRead(
            id="one",
            title="项目一",
            requirements=requirements,
            current_stage="outline",
            outline="第1集 项目一开场",
            created_at=now,
            updated_at=now,
        ),
        "two": ScriptProjectRead(
            id="two",
            title="项目二",
            requirements=requirements.model_copy(update={"theme": "校园"}),
            current_stage="outline",
            outline="第1集 项目二开场",
            created_at=now,
            updated_at=now,
        ),
    }
    path = tmp_path / "projects.json"

    save_projects(path, projects)
    loaded = load_projects(path)

    assert set(loaded) == {"one", "two"}
    assert loaded["one"].outline == "第1集 项目一开场"
    assert loaded["two"].outline == "第1集 项目二开场"

