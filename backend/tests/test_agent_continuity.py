from app import agent


def make_state() -> dict:
    return {
        "project_id": "continuity-test",
        "title": "她在宴会醒来",
        "requirements": {
            "audience": "女频",
            "script_type": "短剧",
            "total_episodes": 60,
            "act1_episodes": 10,
            "act2_episodes": 30,
            "duration_minutes": 1,
            "style": "爽文",
            "theme": "都市",
            "heroine": "高冷",
            "heroine_job": "科学院院士",
            "hero": "沉稳",
            "hero_job": "集团继承人",
            "villain": "伪善型",
            "core_text": "女主重生后在豪门宴会反击。",
        },
        "stage": "outline",
        "notes": "",
        "episode_number": 60,
        "inspiration": (
            "【人物姓名表】\n"
            "女主姓名：容遇；男主姓名：纪止渊；反派姓名：容若瑶。"
        ),
        "outline": "第1集 礼堂惊变\n主要出场人物：女主\n剧情细纲：女主遭遇意外。\n\n第20集 真相露头\n主要出场人物：女主、男主\n剧情细纲：男主发现旧钩子。",
        "outline_until_episode": 20,
        "episode_scripts": {},
        "story_bible": "",
    }


def test_continuing_outline_preserves_existing_episode_blocks(monkeypatch):
    state = make_state()
    continuation = (
        "第21集 宴会交锋\n主要出场人物：容遇、纪止渊\n剧情细纲：新剧情。\n\n"
        "第60集 终局\n主要出场人物：容遇、纪止渊\n剧情细纲：大结局。"
    )
    monkeypatch.setattr(agent, "generate_with_llm", lambda *_args, **_kwargs: continuation)

    result = agent.create_outline(state)

    assert "第1集 礼堂惊变" in result["outline"]
    assert "第20集 真相露头" in result["outline"]
    assert "第21集 宴会交锋" in result["outline"]
    assert "第60集 终局" in result["outline"]
    assert result["outline"].index("第20集") < result["outline"].index("第21集")
    assert "主要出场人物：容遇" in result["outline"]
    assert "女主" not in result["outline"]
    assert "男主" not in result["outline"]


def test_corrupted_outline_recovers_missing_leading_episodes(monkeypatch):
    state = make_state()
    state["outline"] = (
        "第21集 已保存的宴会交锋\n主要出场人物：容遇、纪止渊\n剧情细纲：保留我。\n\n"
        "第60集 已保存的终局\n主要出场人物：容遇、纪止渊\n剧情细纲：保留结局。"
    )
    state["outline_until_episode"] = 60
    repaired = (
        "第1集 补回开场\n主要出场人物：容遇\n剧情细纲：补回。\n\n"
        "第20集 补回卡点\n主要出场人物：容遇、纪止渊\n剧情细纲：补回。\n\n"
        "第21集 模型重复内容\n主要出场人物：容遇\n剧情细纲：不应覆盖。"
    )
    monkeypatch.setattr(agent, "generate_with_llm", lambda *_args, **_kwargs: repaired)

    result = agent.create_outline(state)

    outline = result["outline"]
    assert outline.index("第1集") < outline.index("第20集") < outline.index("第21集") < outline.index("第60集")
    assert "第21集 已保存的宴会交锋" in outline
    assert "第21集 模型重复内容" not in outline


def test_outline_revision_notes_replace_existing_episode_in_selected_range(monkeypatch):
    state = make_state()
    state["episode_number"] = 20
    state["notes"] = "重写第20集，让反转由具体证据触发"
    revised = (
        "第20集 录音反杀\n主要出场人物：容遇、纪止渊\n"
        "剧情细纲：容遇公开原始录音，纪止渊提交时间戳校验。"
    )
    monkeypatch.setattr(agent, "generate_with_llm", lambda *_args, **_kwargs: revised)

    result = agent.create_outline(state)

    assert "第1集 礼堂惊变" in result["outline"]
    assert "第20集 录音反杀" in result["outline"]
    assert "第20集 真相露头" not in result["outline"]


def test_outline_uses_fixed_real_names_in_character_list(monkeypatch):
    state = make_state()
    state["outline"] = ""
    state["outline_until_episode"] = 0
    state["episode_number"] = 1
    generic_outline = (
        "第1集 宴会苏醒\n"
        "主要出场人物：女主、男主、伪善同学\n"
        "剧情细纲：女主当众反击反派，男主注意到她。"
    )
    monkeypatch.setattr(agent, "generate_with_llm", lambda *_args, **_kwargs: generic_outline)

    result = agent.create_outline(state)

    assert "【固定人物姓名表】" in result["story_bible"]
    assert "主要出场人物：容遇、纪止渊、容若瑶" in result["outline"]
    assert "女主" not in result["outline"]
    assert "男主" not in result["outline"]
    assert "反派" not in result["outline"]


def test_outline_continuity_rejects_missing_target_episodes():
    state = make_state()
    state["outline"] = ""
    state["outline_until_episode"] = 0
    state["episode_number"] = 60
    state["candidate_content"] = (
        "第1集 宴会苏醒\n主要出场人物：容遇、纪止渊\n剧情细纲：开局反击。\n结尾钩子：纪止渊出现。\n\n"
        "第20集 真相露头\n主要出场人物：容遇、纪止渊\n剧情细纲：旧案浮现。\n结尾钩子：证据被抢。"
    )

    result = agent.continuity_editor(state)

    assert "分集大纲缺失集号" in result["continuity_report"]
    assert "第2集" in result["continuity_report"]
    assert "第60集" in result["continuity_report"]


def test_outline_continuity_rejects_template_hook_titles():
    state = make_state()
    state["episode_number"] = 25
    state["candidate_content"] = (
        "第21集 第21个钩子\n主要出场人物：容遇、纪止渊\n"
        "剧情细纲：\n1. 容遇追查旧案。\n2. 纪止渊递出线索。\n3. 容若瑶制造误会。\n结尾钩子：第21集的关键选择产生不可逆后果。"
    )

    result = agent.continuity_editor(state)

    assert "模板占位标题或占位钩子" in result["continuity_report"]


def test_fallback_outline_uses_specific_titles_instead_of_numbered_hook_placeholders():
    state = make_state()
    state["outline"] = ""
    state["outline_until_episode"] = 0
    state["episode_number"] = 26

    outline = agent.fallback_outline(state)

    assert "第21个钩子" not in outline
    assert "第26个钩子" not in outline
    assert "关键选择产生不可逆后果" not in outline


def test_fallback_outline_titles_change_with_project_requirements():
    first = make_state()
    first["outline"] = ""
    first["requirements"].update(
        {
            "theme": "宅斗",
            "emotion": "收购并购",
            "heroine_job": "公务员神医",
            "time_background": "古代宅院",
            "core_text": "神医借收购药铺夺回家族产业。",
        }
    )
    second = make_state()
    second["outline"] = ""
    second["requirements"].update(
        {
            "theme": "校园",
            "emotion": "封神流",
            "heroine_job": "游戏高手",
            "time_background": "现代校园",
            "core_text": "游戏高手在校园联赛中揭穿作弊集团。",
        }
    )

    first_titles = [block.splitlines()[0] for _, block in agent.episode_blocks(agent.fallback_outline(first))][:15]
    second_titles = [block.splitlines()[0] for _, block in agent.episode_blocks(agent.fallback_outline(second))][:15]

    assert first_titles != second_titles
    assert "公务员神医" in first_titles[0]
    assert "游戏高手" in second_titles[0]


def test_legacy_fixed_outline_titles_are_migrated_without_changing_episode_bodies():
    state = make_state()
    state["requirements"].update(
        {
            "theme": "宅斗",
            "emotion": "收购并购",
            "heroine_job": "公务员神医",
            "time_background": "古代宅院",
        }
    )
    legacy = (
        "第1集 她被推下车\n主要出场人物：容遇\n剧情细纲：保留第一集正文。\n\n"
        "第2集 授权书落入手心\n主要出场人物：容遇、纪止渊\n剧情细纲：保留第二集正文。"
    )

    migrated = agent.migrate_legacy_outline_titles(legacy, state["requirements"])

    assert "第1集 公务员神医开局遭暗算" in migrated
    assert "第2集 授权书落入手心" not in migrated
    assert "保留第一集正文" in migrated
    assert "保留第二集正文" in migrated


def test_create_outline_streams_llm_tokens_to_callback(monkeypatch):
    state = make_state()
    state["outline"] = ""
    state["outline_until_episode"] = 0
    state["episode_number"] = 1
    streamed: list[str] = []
    state["stream_callback"] = streamed.append
    chunks = [
        "第1集 宴会苏醒\n",
        "主要出场人物：容遇、纪止渊\n",
        "剧情细纲：容遇当众反击。\n结尾钩子：纪止渊递出旧案线索。",
    ]
    monkeypatch.setattr(agent, "stream_with_llm", lambda *_args, **_kwargs: iter(chunks))
    monkeypatch.setattr(agent, "generate_with_llm", lambda *_args, **_kwargs: "")

    result = agent.create_outline(state)

    assert streamed == chunks
    assert "第1集 宴会苏醒" in result["outline"]
    assert "纪止渊递出旧案线索" in result["outline"]


def test_legacy_archetypes_are_not_mistaken_for_character_names():
    state = make_state()
    state["inspiration"] = ""
    state["story_bible"] = (
        "【固定人物与关系】\n"
        "女主：呆萌；身份职业：学生\n"
        "男主：阴郁；身份职业：继承人\n"
        "反派：伪善型"
    )

    cast = agent.fixed_cast(state)

    assert cast["heroine"] != "呆萌"
    assert cast["hero"] != "阴郁"
    assert cast["villain"] != "伪善型"
    assert all(2 <= len(name) <= 4 for name in cast.values())


def test_script_uses_fixed_real_names_for_cast_and_dialogue(monkeypatch):
    state = make_state()
    state["stage"] = "script"
    state["episode_number"] = 21
    generic_script = (
        "第21集\n"
        "21-1 宴会 夜 内\n"
        "人物：女主、男主、反派\n"
        "△女主走向男主，反派拦住她。\n"
        "女主：让开。\n"
        "男主：让她过来。"
    )
    monkeypatch.setattr(agent, "generate_with_llm", lambda *_args, **_kwargs: generic_script)

    result = agent.create_script(state)

    assert "人物：容遇、纪止渊、容若瑶" in result["script"]
    assert "容遇：让开。" in result["script"]
    assert "纪止渊：让她过来。" in result["script"]
    assert "女主" not in result["script"]
    assert "男主" not in result["script"]
    assert "反派" not in result["script"]
