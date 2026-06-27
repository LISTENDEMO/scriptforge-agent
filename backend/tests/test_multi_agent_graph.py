import json

import app.agent as agent_module
from app.agent import script_graph
from app.quality import build_quality_report


def base_state(stage: str = "script") -> dict:
    return {
        "project_id": "quality-test",
        "title": "待生成标题",
        "requirements": agent_module.initial_requirements().model_dump(),
        "stage": stage,
        "notes": "冲突要具体，结尾必须改变人物处境",
        "model_name": "gpt-4.1-mini",
        "episode_number": 1,
        "inspiration": agent_module.fallback_inspiration({"requirements": agent_module.initial_requirements().model_dump()}),
        "outline": "第1集 推下马车\n主要出场人物：沈知意、容若瑶\n剧情细纲：\n1. 沈知意被推下车。\n结尾钩子：怪物逼近。",
        "episode_scripts": {},
        "agents": [],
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
                    "local_score": 9.3,
                    "global_score": 9.2,
                    "evidence": ["候选稿包含实名人物、标准场次和结尾钩子。"],
                    "issues": [],
                    "rewrite_instructions": [],
                },
                ensure_ascii=False,
            )
        return (
            "第1集\n"
            "1-1 荒路 夜 外\n"
            "人物：沈知意、容遇、林晚棠、许昭宁、苏砚秋、顾清禾、纪止渊、顾沉舟、周叙白、陆承安、裴景川、程砚深\n"
            "△沈知意和顾清禾从泥地里站起，盯住远处火光。\n"
            "沈知意：想让我死，就拿证据来换。\n"
            "周叙白：我帮你，但你要先活过今晚。\n"
        )

    monkeypatch.setattr(agent_module, "generate_with_llm", fake_generate)


def test_fallback_inspiration_uses_current_requirements_instead_of_one_fixed_project():
    sci_fi = agent_module.initial_requirements().model_dump()
    sci_fi.update(
        {
            "theme": "科幻",
            "emotion": "技术创新",
            "time_background": "未来深空探险",
            "heroine": "天才工程师",
            "villain": "垄断财团",
            "core_text": "女工程师在深空航站破解能源垄断。",
        }
    )
    palace = agent_module.initial_requirements().model_dump()
    palace.update(
        {
            "theme": "宫斗",
            "emotion": "重生复仇",
            "time_background": "封建王朝",
            "heroine": "废后",
            "villain": "权臣",
            "core_text": "废后重生后在朝堂与后宫之间翻案。",
        }
    )

    sci_fi_text = agent_module.fallback_inspiration({"requirements": sci_fi})
    palace_text = agent_module.fallback_inspiration({"requirements": palace})

    assert sci_fi_text != palace_text
    assert "科幻" in sci_fi_text
    assert "技术创新" in sci_fi_text
    assert "未来深空探险" in sci_fi_text
    assert "宫斗" in palace_text
    assert "封建王朝" in palace_text
    assert "她把追妻火葬场写成了遗书" not in sci_fi_text
    assert "被旧秩序抛弃的女主在极端环境中" not in sci_fi_text


def test_default_fallback_title_and_synopsis_are_not_the_old_fixed_template():
    requirements = agent_module.initial_requirements().model_dump()
    requirements.update(
        {
            "theme": "玄幻",
            "emotion": "追妻火葬场",
            "time_background": "现代都市",
            "core_text": "背景：无；其他要求：无",
        }
    )

    text = agent_module.fallback_inspiration({"requirements": requirements})

    assert "标题：《她把追妻火葬场写成了遗书》" not in text
    assert "一句话梗概：背景：无；其他要求：无" not in text
    assert "。 主角以" not in text
    assert "玄幻" in text
    assert "追妻火葬场" in text


def test_inspiration_prompt_uses_requested_title_formula_examples():
    system, _user = agent_module.build_inspiration_prompt(base_state("inspiration"))

    assert "【情绪事件】+【反差】" in system
    assert "《离婚后，她惊艳了全世界》" in system
    assert "【身份标签】+【身份反差/颠覆性行为】" in system
    assert "《我在精神病院学斩神》" in system
    assert "【世界观】+【反差】/【高燃目标】" in system
    assert "《冰封末世，我屯了百亿物资》" in system
    assert "【时间标签】+【爽点】" in system
    assert "《开局签到荒古圣体》" in system


def test_graph_runs_independent_agents_and_publishes_only_passing_candidate(monkeypatch):
    install_fake_llm(monkeypatch)
    result = script_graph.invoke(base_state())
    names = [item["name"] for item in result["agents"]]

    assert "Requirement Analyst Agent" in names
    assert "RAG Method Agent" in names
    assert "Script Writer Agent" in names
    assert "Continuity Editor Agent" in names
    assert "Quality Scoring Agent" in names
    assert "Publisher Agent" in names
    assert result["quality_status"] == "passed"
    assert result["quality_report"]["total_score"] > 8.5
    assert result["episode_scripts"][1] == result["script"]


def test_graph_publishes_low_scoring_candidate_with_review_warning(monkeypatch):
    install_fake_llm(monkeypatch)

    def always_low(_state):
        return build_quality_report(
            stage="script",
            dimensions={name: 1.0 for name in agent_module.DIMENSION_WEIGHTS},
            local_score=7,
            global_score=7,
            attempt=_state["quality_attempt"],
            issues=["人物动机没有被动作证明"],
            rewrite_instructions=["补足因果动作并强化结尾钩子"],
        )

    monkeypatch.setattr(agent_module, "evaluate_candidate_quality", always_low)
    state = base_state()
    state["script"] = "第1集\n旧的正式正文"
    state["episode_scripts"] = {1: state["script"]}

    result = script_graph.invoke(state)

    assert result["quality_status"] == "blocked"
    assert result["script"] == result["best_candidate"]
    assert result["episode_scripts"][1] == result["best_candidate"]
    assert result["review_candidate"] == result["best_candidate"]
    assert result["script"] != "第1集\n旧的正式正文"
    assert len(result["quality_reports"]) == 1
    assert [item["attempt"] for item in result["quality_reports"]] == [1]
    assert sum(item["name"] == "Revision Agent" for item in result["agents"]) == 0


def test_continuity_editor_rejects_unnamed_professional_roles():
    state = base_state("outline")
    state["candidate_content"] = (
        "第1集 查证\n主要出场人物：林晚棠、周叙白、医院药剂师、亲属若干\n"
        "剧情细纲：\n1. 林晚棠找到药剂师。\n结尾钩子：记录被删。"
    )

    result = agent_module.continuity_editor(state)

    assert "未实名角色" in result["continuity_report"]
    assert "医院药剂师" in result["continuity_report"]


def test_hard_continuity_issue_overrides_an_overconfident_model_score(monkeypatch):
    def overconfident(_state):
        return build_quality_report(
            stage="outline",
            dimensions=agent_module.DIMENSION_WEIGHTS,
            local_score=10,
            global_score=10,
            attempt=1,
        )

    monkeypatch.setattr(agent_module, "evaluate_candidate_quality", overconfident)
    state = base_state("outline")
    state["candidate_content"] = "第1集 查证\n主要出场人物：林晚棠、律师助理\n剧情细纲：证据出现。"
    agent_module.continuity_editor(state)
    result = agent_module.quality_scorer(state)

    assert result["quality_report"]["passed"] is False
    assert result["quality_report"]["total_score"] <= 8.5


def test_script_normalizer_adds_episode_heading_and_removes_trailing_spaces():
    state = base_state("script")
    state["candidate_content"] = "1-1 礼堂 日 内  \n人物：林晚棠、周叙白  "

    result = agent_module.normalize_candidate(state)

    assert result["candidate_content"].startswith("第1集\n1-1 礼堂 日 内\n")
    assert not any(line.endswith(" ") for line in result["candidate_content"].splitlines())


def test_script_normalizer_splits_parenthetical_performance_from_dialogue():
    state = base_state("script")
    state["candidate_content"] = (
        "第1集\n1-1 礼堂 日 内\n人物：林晚棠\n"
        "林晚棠（目光坚定）：所谓的“照顾”，不能成为控制。\n"
        "林晚棠：（冷静）“把遗嘱给我。”"
    )

    result = agent_module.normalize_candidate(state)["candidate_content"]

    assert "△林晚棠目光坚定。\n林晚棠：所谓的“照顾”，不能成为控制。" in result
    assert "△林晚棠冷静。\n林晚棠：把遗嘱给我。" in result


def test_script_normalizer_removes_episode_heading_subtitle():
    state = base_state("script")
    state["candidate_content"] = "第1集 授权之谜\n1-1 葬礼厅 日 内\n人物：林晚棠"

    result = agent_module.normalize_candidate(state)["candidate_content"]

    assert result.splitlines()[0] == "第1集"


def test_continuity_editor_detects_supporting_role_name_contradiction():
    state = base_state("outline")
    state["requirements"]["core_text"] = "父亲姓名：林建国；母亲姓名：沈慧兰。"
    state["candidate_content"] = "第1集 葬礼\n主要出场人物：林晚棠、林建国\n剧情细纲：母亲林建国留下遗嘱。"

    result = agent_module.continuity_editor(state)

    assert "人物关系冲突" in result["continuity_report"]
    assert "林建国既定为父亲" in result["continuity_report"]


def test_continuity_editor_rejects_medical_authority_overreach_and_meta_summary():
    state = base_state("outline")
    state["candidate_content"] = (
        "第1集 查证\n主要出场人物：林晚棠、陈雯\n"
        "剧情细纲：药剂师陈雯确认沈慧兰签署时精神状态异常。\n"
        "结尾钩子：记录出现疑点。\n三集节奏明快，情绪点清晰。"
    )

    result = agent_module.continuity_editor(state)

    assert "专业权限越界" in result["continuity_report"]
    assert "创作总结" in result["continuity_report"]


def test_script_line_grammar_rejects_misordered_scene_and_bare_action():
    state = base_state("script")
    state["candidate_content"] = (
        "第1集\n1-1 场景 日 外 葬礼现场\n人物：林晚棠、周叙白\n"
        "林晚棠推门进入。\n林晚棠（冷静）：把遗嘱给我。"
    )

    result = agent_module.continuity_editor(state)

    assert "正文场次标题不符合" in result["continuity_report"]
    assert "正文存在非标准行" in result["continuity_report"]


def test_outline_rejects_alive_character_marked_as_deceased_and_overstated_legal_conclusion():
    state = base_state("outline")
    state["requirements"]["core_text"] = "父亲姓名：林建国；林建国在葬礼现场交出授权。"
    state["candidate_content"] = (
        "第1集 葬礼\n主要出场人物：林晚棠、林建国\n"
        "剧情细纲：林建国生前授权林晚棠调查，鉴定报告铁证如山揭露伪造真相。"
    )

    result = agent_module.continuity_editor(state)

    assert "时间线冲突" in result["continuity_report"]
    assert "法律结论过度" in result["continuity_report"]


def test_continuity_editor_rejects_evidence_object_conflation():
    state = base_state("script")
    state["candidate_content"] = (
        "第1集\n1-1 葬礼厅 日 内\n人物：林晚棠、林建国\n"
        "△林晚棠接过书面授权。\n△她对比授权文件页码与遗嘱公证副本。\n"
        "林晚棠：两份材料不是同一份。"
    )

    result = agent_module.continuity_editor(state)

    assert "证据对象混淆" in result["continuity_report"]

