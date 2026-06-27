import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.config import get_settings
from app.agent import script_graph
from app.schemas import CoreRequirements


def run_case(case: dict) -> dict:
    requirements = CoreRequirements(
        audience=case["audience"],
        script_type=case["script_type"],
        theme=case["theme"],
        style=case["style"],
        core_text=case["core_text"],
        extra_requirements="RAG 只学习爽点、节奏设计、台词密度和分集结构，不照搬原案例剧情。",
    )
    state = {
        "project_id": f"eval-{case['id']}",
        "title": "未命名剧本",
        "requirements": requirements.model_dump(),
        "stage": "inspiration",
        "notes": "",
        "episode_number": 1,
        "inspiration": "",
        "outline": "",
        "script": "",
    }
    state = script_graph.invoke(state)
    state["stage"] = "outline"
    state = script_graph.invoke(state)
    state["stage"] = "script"
    state["episode_number"] = 1
    state = script_graph.invoke(state)

    combined = "\n".join([state.get("inspiration", ""), state.get("outline", ""), state.get("script", "")])
    missing = [item for item in case["must_include"] if item not in combined]
    return {
        "id": case["id"],
        "passed": not missing and bool(state.get("citations")),
        "missing": missing,
        "citations": len(state.get("citations", [])),
        "agents": [agent["name"] for agent in state.get("agents", [])],
    }


def main() -> int:
    settings = get_settings()
    if not settings.llm_enabled or not settings.openai_api_key:
        print("SKIP generation_eval: 模型 API 未配置，生产链路已禁用本地兜底生成。")
        return 0

    cases_path = Path(__file__).with_name("script_cases.jsonl")
    cases = [json.loads(line) for line in cases_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    results = [run_case(case) for case in cases]
    passed = sum(1 for item in results if item["passed"])

    for item in results:
        status = "PASS" if item["passed"] else "FAIL"
        print(f"{status} {item['id']}: citations={item['citations']} missing={item['missing']} agents={item['agents']}")
    print(f"generation_eval={passed}/{len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
