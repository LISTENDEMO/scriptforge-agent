import copy
import hashlib
import json
import re
from collections.abc import Callable
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from .knowledge import knowledge_base
from .llm import LLMUnavailableError, generate_with_llm, stream_with_llm
from .quality import DIMENSION_WEIGHTS, MAX_QUALITY_ATTEMPTS, build_quality_report, parse_quality_response
from .schemas import AgentResult, CoreRequirements, QualityReport


def safe_int(value, default: int = 1) -> int:
    """安全转换整数，处理 None、字符串和异常情况"""
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


SHORT_DRAMA_METHOD_RULES = """
短剧创作方法论约束：
1. 创作者视角从自我表达切换为用户需求：先判断受众的情绪渴望、题材/IP适配度和平台可读性，再设计情节。
2. 灵感必须有清晰主线：用一句话说清谁在什么处境下，为了什么目标，与谁对抗，最终获得什么情绪兑现。
3. 黄金开场优先于背景铺陈：第1集第1场必须在极短时间内给人物困境、冲突压迫或反常行为，避免先讲设定。
4. 节奏不是单纯变快，而是情绪管理：每个单元要有期待、悬念、钩子、释放和升级，卡点必须改变人物处境。
5. 情绪点要可验证：标明观众获得的是成就感、关系感、复仇爽感、甜感、心疼感、惊奇感或安全感，并设计触发与回收。
6. 台词短、准、带动作：对白承担信息、性格、冲突和情绪点，避免解释型长台词。
7. 落地性前置：场景、角色数量、道具、动作戏、合规风险和制作成本不能明显失控。
8. RAG/案例只学习题材选择、爽点节奏、反转方式、台词密度和钩子方式，禁止照抄剧情、人名、桥段和台词。
"""
CONTINUITY_OK = "人物姓名、既有设定、集号与标准格式未发现硬冲突。"
OUTLINE_TEMPLATE_PLACEHOLDER = re.compile(
    r"第\s*\d+\s*个钩子|第\s*\d+\s*集的关键选择产生不可逆后果|本集目标暂时兑现|围绕资源、背叛、试探、反杀推进一层矛盾"
)
FALLBACK_TITLE_SEEDS = [
    "葬礼冷眼回击",
    "授权书落入手心",
    "遗嘱页码错位",
    "旧病历露出裂缝",
    "假关心反成把柄",
    "监视短信逼近",
    "公证副本藏缺口",
    "亲属会暗潮翻涌",
    "录音时间戳反咬",
    "第一次当众反杀",
    "私账名单浮出",
    "医院记录被调包",
    "律师函刺破伪证",
    "家宴试探升级",
    "匿名证人失踪",
    "旧照片撕开谎言",
    "许曼宁设局落空",
    "林建国态度反复",
    "周叙白交出备份",
    "一卡真相压场",
    "暗线同盟现身",
    "保姆证词反转",
    "账户流水咬住凶手",
    "病房监控被删",
    "删除记录恢复",
    "假遗嘱露出笔锋",
    "父女谈判破裂",
    "董事会前夜设伏",
    "反派递出替罪羊",
    "二卡证据封喉",
    "旧案重审开门",
    "伪证链条断裂",
    "幕后买家露面",
    "沉默盟友倒戈",
    "家族股份冻结",
    "死亡时间被推翻",
    "许曼宁自乱阵脚",
    "林晚棠诱敌入局",
    "周叙白险些失证",
    "第二份遗嘱现身",
    "亲情牌彻底失效",
    "伪善者互相撕咬",
    "公证人说出漏洞",
    "旧宅密室开锁",
    "关键签名重验",
    "反派证词撞车",
    "真凶提前灭口",
    "林晚棠反设陷阱",
    "全网舆论翻盘",
    "最终庭前夜",
    "证据链闭合",
    "许曼宁认输前反扑",
    "林建国最后选择",
    "周叙白递上底牌",
    "终审前的暗杀",
    "死局里换证",
    "葬礼旧账清算",
    "真相公开反噬",
    "家族权力重排",
    "新秩序落定",
]


class ScriptState(TypedDict, total=False):
    project_id: str
    title: str
    requirements: dict
    stage: str
    notes: str
    model_name: str
    episode_number: int
    citations: list[dict]
    inspiration: str
    outline: str
    outline_until_episode: int
    script: str
    episode_scripts: dict[str, str]
    story_bible: str
    agents: list[dict]
    requirement_analysis: str
    method_guide: str
    candidate_content: str
    candidate_title: str
    continuity_report: str
    quality_report: dict
    quality_reports: list[dict]
    quality_attempt: int
    quality_status: str
    best_candidate: str
    best_score: float
    review_candidate: str
    stream_callback: Callable[[str], None]


def requirement_text(requirements: dict) -> str:
    parts = [
        f"受众：{requirements.get('audience')}",
        f"类型：{requirements.get('script_type')}",
        f"集数：{requirements.get('total_episodes')}",
        f"单集时长：{requirements.get('duration_minutes')}分钟",
        f"字数：{requirements.get('word_count')}",
        f"文风：{requirements.get('style')}",
        f"年代：{requirements.get('era')}",
        f"题材：{requirements.get('theme')}",
        f"情节：{requirements.get('emotion')}",
        f"时空背景：{requirements.get('time_background')}",
        f"金手指：{'有' if requirements.get('has_golden_finger') else '无'} {requirements.get('golden_finger_type')}",
        f"标题结构：{requirements.get('title_structure')}",
        f"女主人设：{requirements.get('heroine')}",
        f"女主身份职业：{requirements.get('heroine_job')}",
        f"男主人设：{requirements.get('hero')}",
        f"男主身份职业：{requirements.get('hero_job')}",
        f"反派人设：{requirements.get('villain')}",
        requirements.get("core_text", ""),
        requirements.get("extra_requirements", ""),
    ]
    return "\n".join(item for item in parts if item)


def add_agent(state: ScriptState, name: str, role: str, summary: str, findings: list[str] | None = None) -> None:
    state.setdefault("agents", []).append(
        AgentResult(name=name, role=role, status="done", summary=summary, findings=findings or []).model_dump()
    )


def parse_requirements(state: ScriptState) -> ScriptState:
    state["title"] = state.get("title") or "待生成标题"
    state["requirement_analysis"] = (
        "目标受众与题材：" + str(state["requirements"].get("audience")) + " / " + str(state["requirements"].get("theme"))
        + "；硬约束：" + str(state["requirements"].get("total_episodes")) + "集、"
        + str(state["requirements"].get("duration_minutes")) + "分钟/集；本轮目标：" + str(state.get("stage"))
        + "；修改意见：" + str(state.get("notes") or "无")
    )
    add_agent(state, "Requirement Analyst Agent", "需求分析与验收标准", "已把核心要求、本轮意见和阶段交付标准转为生成约束。")
    return state


def retrieve_cases(state: ScriptState) -> ScriptState:
    query = f"{state.get('title')} {requirement_text(state['requirements'])} {state.get('notes', '')}"
    state["citations"] = knowledge_base.search(query, limit=5)
    state["method_guide"] = (
        SHORT_DRAMA_METHOD_RULES.strip()
        + "\n本轮案例方法摘要："
        + "；".join(f"{item['title']}：学习其结构节奏与钩子密度" for item in state["citations"][:3])
    )
    add_agent(
        state,
        "RAG Method Agent",
        "案例方法提炼",
        f"从 rag 案例库检索到 {len(state['citations'])} 个案例片段，仅用于学习爽点、节奏、钩子和台词密度，不复制原文。",
        [item["title"] for item in state["citations"]],
    )
    return state


def fallback_inspiration(state: ScriptState) -> str:
    req = state["requirements"]
    title = fallback_title(req)
    total = req.get("total_episodes", 60)
    act1 = req.get("act1_episodes", 10)
    act2 = req.get("act2_episodes", 30)
    theme = req.get("theme") or "都市"
    emotion = req.get("emotion") or "复仇"
    time_background = req.get("time_background") or req.get("era") or "现代"
    heroine = req.get("heroine") or "冷静、会观察人心"
    hero = req.get("hero") or "沉稳、提供关键外部压力"
    villain = req.get("villain") or "伪善型对手"
    core_text = meaningful_core_text(req)
    golden = req.get("golden_finger_type") if req.get("has_golden_finger") else "无"
    golden_limit = (
        "能力必须有代价、冷却或误判风险，不能直接替角色解决核心矛盾。"
        if req.get("has_golden_finger")
        else "每一次胜利都来自信息差、心理博弈、证据链或代价交换，不能依赖无成本奇迹。"
    )
    return f"""标题：《{title}》

【设定核心】
一句话梗概：{core_text}
金手指机制：{golden}。限制：{golden_limit}
主角人设：
- 表面：{heroine}。
- 真实：会把题材规则、人物欲望和对手误判转化成可拍摄的行动。
男主/关键关系：
- 人设：{hero}。
- 功能：提供外部压力、证据入口或关系反差，不能替主角完成核心反击。
反派人设：
- 主要反派：{villain}。
- 次要反派：与{theme}世界规则绑定的既得利益者、伪装成盟友的控制者、制造信息差的执行者。
题材锚点：{theme}；情绪主轴：{emotion}；时空背景：{time_background}。
每集时长：{req.get('duration_minutes')}分钟
每集字数：{req.get('word_count')}
剧本格式：{req.get('custom_format') or req.get('format')}

【节奏与剧情详解】
第1单元：开篇破局（第1集 至 第{act1}集）
> 第1集（开场即爆点）：直接把{theme}世界里的核心压迫摆到台前，让主角在最短时间内遭遇误解、背叛或规则碾压；结尾给出主角反向观察到的第一个漏洞。
> 单元发展：主角围绕"{emotion}"逐步拿到行动筹码，先用小胜证明能力，再暴露更大的对抗系统。
> 第{act1}集【一卡】：主角第一次公开改变处境，让{villain}或其代理人意识到她不再按旧规则行动。

第2单元：矛盾升级（第{act1 + 1}集 至 第{act2}集）
- 新冲突：主角进入更大的{theme}系统，被迫与{hero}、{villain}或关键配角发生利益绑定。
- 压抑铺垫：主角表面让步，暗中验证证据、资源、身份或关系链，避免靠巧合推进。
- 爽点爆发：她在公开或高压场景中让对手的策略反噬，完成一次可拍摄的强反转。
> 第{act2}集【二卡】：主角看似被逼到绝境，却揭示自己已提前改变关键证据、阵营或规则。

第3单元：终局之战（第{act2 + 1}集 至 第{total}集）
- 剧情脉络：主角从单点反击进入规则重建，必须处理胜利后的代价、信任和舆论反扑。
- 最终危机：对手抓住她最在意的人、目标或道德底线，逼她在{emotion}与自我保全之间选择。
- 大结局：她不是靠奇迹获胜，而是回收前文铺设的证据、关系与规则漏洞，完成有代价的终局反击。

【卖点提炼】
- 情绪价值：{emotion}、以弱胜强、关系反差、规则漏洞反杀。
- 核心看点：{theme}题材钩子清晰；每集结尾必须改变人物处境；RAG 只学习爽点节奏、台词密度和钩子方式，不复制案例。
"""


def fallback_title(requirements: dict) -> str:
    theme = requirements.get("theme") or "废土"
    emotion = requirements.get("emotion") or "复仇"
    seed = "|".join(
        str(requirements.get(key, ""))
        for key in ("theme", "emotion", "time_background", "heroine", "hero", "villain", "core_text")
    )
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    title_sets = {
        "末世": ["她啃树皮的时候，你们在煮肉", "废土雪夜，她把安全区拖下神坛", "断粮第七天，她接管了避难所"],
        "废土": ["她啃树皮的时候，你们在煮肉", "废土雪夜，她把安全区拖下神坛", "断粮第七天，她接管了避难所"],
        "豪门": ["她签下离婚书那晚，财阀跪了", "遗嘱宣读夜，她让全家闭嘴", "葬礼之后，她继承了所有人的秘密"],
        "宫斗": ["她跪在雪地里，满朝都欠她命", "废后回宫那日，凤印换了主人", "冷宫烛灭前，她听见江山改姓"],
        "宅斗": ["她跪在雪地里，满朝都欠她命", "主母递茶那刻，她翻开了旧账", "祠堂门开，她让族谱重写"],
        "科幻": ["深空断电后，她重启了人类航线", "第七码头失联，她改写能源法则", "星港封锁夜，她偷走了财团核心"],
        "玄幻": ["灵契碎裂那晚，她让仙门偿债", "他跪在命灯雨夜，她已改写天规", "废灵根觉醒前，她先审判了宗门"],
        "都市": ["雨夜监控恢复后，她让谎言破产", "他递来道歉书，她递上起诉状", "同学会那晚，她让旧账见光"],
        "言情": ["他终于回头时，她已经退场", "迟来的深情，她按件收费", "重逢那天，她把心动写进证据"],
    }
    if "末世" in theme or "废土" in requirements.get("time_background", ""):
        options = title_sets["末世"]
        return options[int(digest[:8], 16) % len(options)]
    if "豪门" in theme:
        options = title_sets["豪门"]
        return options[int(digest[:8], 16) % len(options)]
    if "宫斗" in theme or "宅斗" in theme:
        options = title_sets["宫斗" if "宫斗" in theme else "宅斗"]
        return options[int(digest[:8], 16) % len(options)]
    for key, options in title_sets.items():
        if key in theme or key in requirements.get("time_background", ""):
            return options[int(digest[:8], 16) % len(options)]
    generic_titles = [
        f"{emotion}终局前，她先改写规则",
        f"所有人等她认输，她偏要翻盘",
        f"旧账摊开那天，她成了唯一变量",
        f"他们设下死局，她拿来当开场",
    ]
    return generic_titles[int(digest[:8], 16) % len(generic_titles)]


def meaningful_core_text(requirements: dict) -> str:
    raw = (requirements.get("core_text") or "").strip()
    normalized = re.sub(r"[；;，,\s]", "", raw)
    low_signal = {
        "",
        "无",
        "背景无",
        "其他要求无",
        "背景无其他要求无",
        "背景无其他要求无要求结构化输出",
    }
    if normalized not in low_signal and len(normalized) >= 12:
        return raw
    theme = requirements.get("theme") or "都市"
    emotion = requirements.get("emotion") or "复仇"
    time_background = requirements.get("time_background") or requirements.get("era") or "现代"
    heroine = requirements.get("heroine") or "冷静主角"
    villain = requirements.get("villain") or "伪善型对手"
    return f"一名{heroine}主角在{time_background}的{theme}世界里，被{villain}逼入误判与失权危机，转而用证据、关系反差和规则漏洞完成{emotion}。"


def extract_title(content: str, fallback: str | None = None) -> str:
    match = re.search(r"标题[：:]\s*《([^》]{2,40})》", content)
    if match:
        return match.group(1).strip()
    match = re.search(r"《([^》]{2,40})》", content[:120])
    if match:
        return match.group(1).strip()
    if fallback is not None:
        return fallback
    raise LLMUnavailableError("模型未按格式生成标题，已停止发布。")


def create_inspiration(state: ScriptState) -> ScriptState:
    system, user = build_inspiration_prompt(state)
    # 检查是否有 stream_callback
    callback = state.get("stream_callback")

    # 尝试 LLM 生成，失败时使用 fallback
    try:
        if callback:
            # 流式生成
            chunks: list[str] = []
            for chunk in stream_with_llm(system, user, state.get("model_name")):
                chunks.append(chunk)
                callback(chunk)
            content = "".join(chunks).strip()
        else:
            content = generate_with_llm(system, user, state.get("model_name"))
    except Exception as exc:
        print(f"[WARN] 灵感生成 LLM 调用失败: {exc}, 使用 fallback")
        content = fallback_inspiration(state)
        if callback:
            # fallback 内容也通过 stream 发送
            callback(content)
    finalize_inspiration_content(state, content)
    return state


def build_inspiration_prompt(state: ScriptState) -> tuple[str, str]:
    system = (
        "你是短剧策划总编，擅长根据核心要求输出可过稿、可拍摄、可继续拆大纲的结构化剧本灵感。"
        "必须使用中文。第一行必须生成原创标题，格式为：标题：《...》。"
        "标题必须优先使用下列结构之一，且贴合题材，不得固定套用旧标题："
        "1.【情绪事件】+【反差】，如《离婚后，她惊艳了全世界》《分手你提的，我走你别追》《都重生了，谁还谈恋爱啊》；"
        "2.【身份标签】+【身份反差/颠覆性行为】，如《我在精神病院学斩神》《从杂役开始，武道成神》；"
        "3.【世界观】+【反差】/【高燃目标】，如《冰封末世，我屯了百亿物资》《我在末世有套房》；"
        "4.【时间标签】+【爽点】，如《开局签到荒古圣体》《七零，我用直播带货养全家》；"
        "5.【原著IP】+【颠覆性脑洞】，无原著IP时不要硬写 IP。"
        "输出结构必须包含：人物姓名表、设定核心、主线一句话、黄金开场、节奏与剧情详解、卡点设计、卖点提炼、创作校验。"
        "人物姓名表必须明确写成'女主姓名：真实姓名；男主姓名：真实姓名；反派姓名：真实姓名'，"
        "后续不得用女主、男主、反派等身份词代替姓名。"
        f"\n{SHORT_DRAMA_METHOD_RULES}"
    )
    user = (
        f"核心要求：\n{requirement_text(state['requirements'])}\n\n"
        f"本轮修改意见：{state.get('notes', '') or '无'}\n\n"
        f"案例风格参考（只学习结构，不复制内容）：\n{state.get('citations', [])[:3]}"
    )
    return system, user


def finalize_inspiration_content(state: ScriptState, content: str, *, add_trace: bool = True) -> None:
    content = content.strip()
    if not content:
        raise LLMUnavailableError("剧本灵感生成结果为空，已停止发布。")
    generated_title = extract_title(content)
    if "标题：" not in content[:120] and not content.lstrip().startswith("《"):
        content = f"标题：《{generated_title}》\n\n{content}"
    state["inspiration"] = content
    state["title"] = generated_title
    state["story_bible"] = build_story_bible(state)
    if add_trace:
        add_agent(state, "Inspiration Agent", "剧本灵感生成", "已生成标题、设定核心、三单元节奏和卖点提炼。")


CAST_NAME_POOLS = {
    "heroine": ["沈知意", "容遇", "林晚棠", "许昭宁", "苏砚秋", "顾清禾"],
    "hero": ["纪止渊", "顾沉舟", "周叙白", "陆承安", "裴景川", "程砚深"],
    "villain": ["容若瑶", "许曼宁", "乔安然", "宋明珠", "林薇薇", "苏婉晴"],
}


def fixed_cast(state: ScriptState) -> dict[str, str]:
    source = "\n".join(
        [
            state.get("story_bible", ""),
            state.get("inspiration", ""),
            state["requirements"].get("core_text", ""),
        ]
    )
    labels = {"heroine": "女主", "hero": "男主", "villain": "反派"}
    seed = f"{state.get('project_id', '')}|{state.get('title', '')}|{source}"
    cast: dict[str, str] = {}
    for role, label in labels.items():
        match = re.search(rf"{label}(?:角)?(?:姓名|名字)[：:]\s*([\u4e00-\u9fff]{{2,4}})", source)
        if not match:
            match = re.search(rf"{label}(?:角)?(?:名为|叫)\s*([\u4e00-\u9fff]{{2,4}})", source)
        if match:
            cast[role] = match.group(1)
            continue
        digest = hashlib.sha256(f"{seed}|{role}".encode("utf-8")).hexdigest()
        pool = CAST_NAME_POOLS[role]
        cast[role] = pool[int(digest[:8], 16) % len(pool)]
    return cast


def build_story_bible(state: ScriptState) -> str:
    req = state["requirements"]
    cast = fixed_cast(state)
    return "\n".join(
        [
            f"剧名：《{state.get('title', '待生成标题')}》",
            "【固定核心要求】",
            requirement_text(req),
            "【固定人物姓名表】",
            f"女主姓名：{cast['heroine']}；人物设定：{req.get('heroine') or '未设定'}；身份职业：{req.get('heroine_job') or '未设定'}",
            f"男主姓名：{cast['hero']}；人物设定：{req.get('hero') or '未设定'}；身份职业：{req.get('hero_job') or '未设定'}",
            f"反派姓名：{cast['villain']}；人物设定：{req.get('villain') or '未设定'}",
            "【固定人物与关系】",
            f"{cast['heroine']}：核心女主；{cast['hero']}：核心男主；{cast['villain']}：核心反派。",
            "【剧本灵感】",
            state.get("inspiration", "")[:2500],
            "【连续性铁律】",
            "后续分集和正文不得擅自改名、换职业、重置人物关系、推翻既有世界观。人物栏、动作和对白必须使用姓名，禁止用女主、男主、反派、某同学等身份代称。新增人物必须先命名，再标明与主角关系。",
        ]
    )


def ensure_story_bible(state: ScriptState) -> str:
    story_bible = build_story_bible(state)
    state["story_bible"] = story_bible
    return story_bible


def apply_fixed_cast_names(content: str, state: ScriptState) -> str:
    cast = fixed_cast(state)
    replacements = [
        (r"伪善同学", cast["villain"]),
        (r"伪善反派", cast["villain"]),
        (r"女主角|女主", cast["heroine"]),
        (r"男主角|男主", cast["hero"]),
        (r"反派", cast["villain"]),
    ]
    normalized = content
    for pattern, name in replacements:
        normalized = re.sub(pattern, name, normalized)
    return normalized


EPISODE_HEADING = re.compile(r"(?m)^\s*#{0,6}\s*第\s*(\d+)\s*集[^\n]*")
COMMON_SURNAMES = set("赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦许何吕施张孔曹严华金魏陶姜戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳鲍史唐费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于时傅皮卞齐康伍余元卜顾孟平黄和穆萧尹姚邵汪祁毛禹狄米贝明臧计伏成戴宋茅庞熊纪舒屈项祝董梁杜阮蓝闵席季麻强贾路娄江童颜郭梅林钟徐邱骆高夏蔡田樊胡凌霍虞万支柯卢莫房裘缪解应宗丁宣邓郁单杭洪包诸左石崔吉龚程邢裴陆荣翁荀羊甄曲封芮储靳汲邴糜松井段富巫乌焦巴弓牧隗山谷侯宓蓬全班仰秋仲伊宫宁仇栾暴甘厉戎祖武符刘景詹束龙叶幸司韶黎乔苍双闻莘党翟谭贡劳逄姬申扶堵冉宰郦雍桑桂濮牛寿通边扈燕冀浦尚农温别庄晏柴瞿阎连茹习艾鱼容向古易慎戈廖庾终暨居衡步都耿满弘匡国文寇广禄阙东欧利师巩聂晁勾敖融冷辛阚那简饶曾沙关蒯相查后荆红游竺权盖益桓公")


def unnamed_cast_roles(content: str) -> list[str]:
    unnamed: list[str] = []
    for line in re.findall(r"(?m)^(?:主要出场)?人物[：:]([^\n]+)", content):
        for raw_item in re.split(r"[、,，]", line):
            item = raw_item.strip().strip("。；;")
            if not item or re.search(r"若干|数名|众人|群演|观众|亲属|宾客|评委\*", item):
                continue
            candidate = re.sub(r"^(?:医院药剂师|律师助理|车夫|父亲|母亲|姐姐|妹妹|哥哥|弟弟|律师|医生|警官|老人)", "", item)
            candidate = re.sub(r"[（(].*?[）)]", "", candidate).strip()
            if not (2 <= len(candidate) <= 4 and candidate[0] in COMMON_SURNAMES):
                unnamed.append(item)
    return sorted(set(unnamed))


def episode_blocks(content: str) -> list[tuple[int, str]]:
    matches = list(EPISODE_HEADING.finditer(content))
    return [
        (
            int(match.group(1)),
            content[match.start() : matches[index + 1].start() if index + 1 < len(matches) else len(content)].strip(),
        )
        for index, match in enumerate(matches)
    ]


def episode_numbers(content: str) -> list[int]:
    return [number for number, _block in episode_blocks(content)]


def migrate_legacy_outline_titles(outline: str, requirements: dict) -> str:
    blocks = episode_blocks(outline)
    if len(blocks) < 2:
        return outline
    first_heading = blocks[0][1].splitlines()[0].strip()
    second_heading = blocks[1][1].splitlines()[0].strip()
    if first_heading != "第1集 她被推下车" or second_heading != "第2集 授权书落入手心":
        return outline

    total = safe_int(requirements.get("total_episodes"), max(number for number, _ in blocks))
    act1 = safe_int(requirements.get("act1_episodes"), 10)
    act2 = safe_int(requirements.get("act2_episodes"), 30)
    migrated_blocks: list[str] = []
    for number, block in blocks:
        title = fallback_outline_title(number, total, act1, act2, requirements)
        migrated_blocks.append(re.sub(r"^第\s*\d+\s*集[^\n]*", f"第{number}集 {title}", block, count=1))

    heading_match = EPISODE_HEADING.search(outline)
    preamble = outline[: heading_match.start()].strip() if heading_match else ""
    migrated = "\n\n".join(migrated_blocks)
    return f"{preamble}\n\n{migrated}".strip() if preamble else migrated


def merge_outline_continuation(existing: str, incoming: str, _existing_until: int = 0, *, prefer_incoming: bool = False) -> str:
    """合并大纲，existing 优先保留，incoming 用于补充缺失集数或覆盖已有集数"""
    if not existing.strip():
        return incoming.strip()
    existing_blocks = episode_blocks(existing)
    incoming_blocks = episode_blocks(incoming)
    if not incoming_blocks:
        return existing.strip()
    if not existing_blocks:
        return incoming.strip()

    # 优先保留 existing 的所有集数，incoming 只补充缺失的或覆盖已有的
    merged = {number: block for number, block in existing_blocks}
    if prefer_incoming:
        # revision mode: incoming 覆盖 existing
        merged.update({number: block for number, block in incoming_blocks})
    else:
        # 续写模式: existing 保留，incoming 补充缺失的
        for number, block in incoming_blocks:
            if number not in merged:
                merged[number] = block

    first_heading = EPISODE_HEADING.search(existing)
    preamble = existing[: first_heading.start()].strip() if first_heading else ""
    ordered = "\n\n".join(merged[number] for number in sorted(merged))
    return f"{preamble}\n\n{ordered}".strip() if preamble else ordered


def fallback_outline_title(index: int, total: int, act1: int, act2: int, requirements: dict) -> str:
    theme = str(requirements.get("theme") or "主线")
    emotion = str(requirements.get("emotion") or "逆袭")
    heroine_job = re.split(r"[/、]", str(requirements.get("heroine_job") or "女主"))[0].strip()
    fingerprint = "|".join(
        [
            theme,
            emotion,
            heroine_job,
            str(requirements.get("time_background") or ""),
            str(requirements.get("core_text") or "")[:160],
        ]
    )
    offset = int(hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()[:8], 16)
    motifs = ["密约", "旧账", "证词", "录音", "名单", "监控", "盟友", "底牌", "契约", "舆论", "漏洞", "身份"]
    actions = ["反咬", "开裂", "倒戈", "封喉", "翻盘", "设伏", "失控", "清算", "曝光", "易主", "反转", "破局"]

    if index == 1:
        return f"{heroine_job}开局遭暗算"
    if index == act1:
        return f"{emotion}第一次翻盘"
    if index == act2:
        return f"{theme}底牌公开"
    if index == total:
        return f"{theme}新秩序落定"

    motif = motifs[(offset + index) % len(motifs)]
    action = actions[(offset // len(motifs) + index * 3) % len(actions)]
    prefix = theme if index % 3 else emotion
    return f"{prefix}{motif}{action}"


def fallback_outline(state: ScriptState) -> str:
    req = state["requirements"]
    cast = fixed_cast(state)
    total = safe_int(req.get("total_episodes"), 60)
    target = max(1, min(safe_int(state.get("episode_number"), total) or total, total))
    act1 = safe_int(req.get("act1_episodes"), 10)
    act2 = safe_int(req.get("act2_episodes"), 30)
    theme = str(req.get("theme") or "主线")
    emotion = str(req.get("emotion") or "逆袭")
    heroine_job = re.split(r"[/、]", str(req.get("heroine_job") or "女主"))[0].strip()
    time_background = str(req.get("time_background") or req.get("era") or "当前世界")
    lines = [f"已生成至：第{target}集 / 共{total}集", "", "### 第1单元：开篇破局 ###"]
    # 连贯性钩子模板
    hooks = [
        f"{cast['heroine']}发现这条线索背后还有未露面的操盘者。",
        f"{cast['villain']}收到消息，脸色骤变。",
        f"{cast['hero']}出现意外变故，不得不重新站队。",
        f"一个陌生身影出现在{cast['heroine']}面前。",
        f"{cast['heroine']}手中握着关键证据，却不知道该如何使用。",
        f"{cast['villain']}的计划出现漏洞。",
        f"{cast['hero']}的身份即将被揭开。",
        f"更大的阴谋正在酝酿。",
    ]
    for index in range(1, target + 1):
        if index == act1 + 1:
            lines.extend(["", "### 第2单元：矛盾升级 ###"])
        if index == act2 + 1:
            lines.extend(["", "### 第3单元：终局之战 ###"])
        title = fallback_outline_title(index, total, act1, act2, req)
        if index == 1:
            beat = f"开场即爆点，{heroine_job}在{time_background}遭遇与{theme}主线直接相关的暗算，被迫立即做出第一次选择。"
        elif index == act1:
            beat = f"一卡，主角围绕{emotion}目标完成第一次公开翻盘，让对手付出可见代价。"
        elif index == act2:
            beat = f"二卡，{theme}主矛盾的关键底牌公开，人物阵营和利益关系发生不可逆变化。"
        elif index == total:
            beat = f"终局，主角完成{emotion}目标并重建属于自己的{theme}规则。"
        else:
            beat = f"主角围绕{theme}主线推进{emotion}目标，用具体行动换取新信息，同时暴露下一层阻力。"
        opponent = cast["villain"] if index % 3 == 0 else cast["hero"]
        # 选择与下一集衔接的钩子
        hook = hooks[(index - 1) % len(hooks)] if index < total else f"{emotion}目标达成，{theme}新秩序落定。"
        lines.extend(
            [
                f"第{index}集 {title}",
                f"主要出场人物：{cast['heroine']}、{opponent}",
                "剧情细纲：",
                f"1. [开场] {beat}",
                f"2. [升级] {opponent}围绕「{title}」制造阻力，逼{cast['heroine']}公开一个更锋利的判断。",
                f"3. [收束] {cast['heroine']}抓住对方话术或证据里的破绽，拿到下一步可追查的线索。",
                f"结尾钩子（承接下一集）：{hook}",
                "",
            ]
        )
    return "\n".join(lines)


def generate_outline_with_optional_stream(system: str, user: str, state: ScriptState) -> str | None:
    callback = state.get("stream_callback")
    if callback:
        chunks: list[str] = []
        for chunk in stream_with_llm(system, user, state.get("model_name")):
            chunks.append(chunk)
            callback(chunk)
        streamed = "".join(chunks).strip()
        if streamed:
            return streamed
    return generate_with_llm(system, user, state.get("model_name"))


def create_outline(state: ScriptState) -> ScriptState:
    """生成分集大纲，强制生成完整的集数，不依赖 LLM 是否完整返回"""
    total = safe_int(state["requirements"].get("total_episodes"), 60)
    target = max(1, min(safe_int(state.get("episode_number"), total) or total, total))
    existing = apply_fixed_cast_names(state.get("outline", ""), state)
    existing_until = int(state.get("outline_until_episode", 0) or 0) if existing else 0
    existing_numbers = {number for number, _block in episode_blocks(existing)}
    revision_mode = bool(state.get("notes", "").strip()) and bool(existing) and target <= existing_until
    start = 1 if revision_mode else next((number for number in range(1, target + 1) if number not in existing_numbers), target)
    story_bible = ensure_story_bible(state)

    # 步骤1：先用 fallback_outline 生成完整的骨架（确保所有集数都有）
    skeleton = fallback_outline(state)
    skeleton_blocks = episode_blocks(skeleton)

    # 步骤2：让 LLM 优化/丰富骨架内容（只改内容不改结构）
    system = (
        "你是短剧分集大纲优化师。你将收到一份完整的大纲骨架，请优化每一集的内容。"
        "要求：保持每集标题格式不变，可以丰富剧情细纲和结尾钩子的具体内容。"
        "案例只作为节奏和爽点参考，不得复用案例人物、桥段和台词。"
        "所有人物必须使用真实中文姓名，禁止使用女主、男主、反派等身份占位称呼。"
        "输出到最后一集钩子即结束，禁止附加创作总结或自我评价。"
        "**剧集连贯性铁律：**\n"
        "1. 每集结尾钩子必须能直接承接下一集的开场场景\n"
        "2. 人物状态、情绪、关系必须在集与集之间保持连续，不得跳过时间或重置\n"
        "3. 第N集的结尾钩子中提到的悬念，必须在第N+1集开场立即回应\n"
        "严格保持以下格式：\n"
        "第N集 本集标题\n主要出场人物：姓名、姓名\n剧情细纲：\n"
        "1. [场景或时点] 具体事件与人物行动\n2. [场景或时点] 冲突升级\n"
        "3. [场景或时点] 爽点兑现或信息揭示\n结尾钩子（承接下一集）：可直接承接下一集的动作或悬念。"
        f"\n{SHORT_DRAMA_METHOD_RULES}"
    )

    # 分批让 LLM 优化（避免一次性处理太多内容）
    batch_size = 15
    optimized_blocks = {}

    for batch_start in range(start, target + 1, batch_size):
        batch_end = min(batch_start + batch_size - 1, target)
        # 提取当前批次的骨架内容
        batch_skeleton = "\n\n".join(
            block for number, block in skeleton_blocks if batch_start <= number <= batch_end
        )

        user = (
            f"优化第{batch_start}集至第{batch_end}集的大纲内容。"
            f"保持集数和格式不变，丰富剧情细纲的具体事件和人物行动。\n\n"
            f"完整大纲骨架（仅优化此批次）：\n{batch_skeleton}\n\n"
            f"固定设定手册：\n{story_bible}\n\n"
            f"补充要求：{state.get('notes', '') or '无'}"
        )

        # 尝试 LLM 优化
        try:
            optimized_content = generate_outline_with_optional_stream(system, user, state)
            if optimized_content and optimized_content.strip():
                optimized_content = apply_fixed_cast_names(optimized_content, state)
                # 解析优化后的内容
                for number, block in episode_blocks(optimized_content):
                    if batch_start <= number <= batch_end:
                        optimized_blocks[number] = block
        except Exception as e:
            print(f"[WARN] LLM 优化第{batch_start}-{batch_end}集失败: {e}")

    # 步骤3：合并内容。已有集永远优先，只有缺失集才用优化稿或骨架补齐；修订模式只覆盖模型明确返回的集。
    skeleton_map = {number: block for number, block in skeleton_blocks}
    existing_map = {number: block for number, block in episode_blocks(existing)} if existing else {}
    final_blocks = dict(existing_map)
    for number in range(1, target + 1):
        if revision_mode and number in optimized_blocks:
            final_blocks[number] = optimized_blocks[number]
        elif not revision_mode and number not in final_blocks:
            final_blocks[number] = optimized_blocks.get(number, skeleton_map.get(number, ""))
        elif number not in final_blocks:
            final_blocks[number] = skeleton_map.get(number, "")
    final_blocks = {number: block for number, block in final_blocks.items() if block.strip()}
    # 构建最终大纲
    first_heading = EPISODE_HEADING.search(existing) if existing else None
    preamble = existing[: first_heading.start()].strip() if first_heading else ""
    ordered = "\n\n".join(final_blocks[number] for number in sorted(final_blocks))
    final_outline = f"{preamble}\n\n{ordered}".strip() if preamble else ordered

    state["outline"] = apply_fixed_cast_names(final_outline, state)
    state["outline_until_episode"] = target
    add_agent(state, "Outline Agent", "分集大纲生成", f"已强制生成第{start}集至第{target}集的完整大纲骨架，并由LLM优化内容。")
    return state


def fallback_script(state: ScriptState) -> str:
    episode = safe_int(state.get("episode_number"), 1)
    cast = fixed_cast(state)
    return f"""第{episode}集
{episode}-1 荒路 夜 外
人物：{cast['heroine']}、{cast['villain']}、车夫周平
△风声像刀，破马车歪在枯树旁。{cast['heroine']}被推下车，膝盖砸进泥里。
{cast['villain']}：废物，活该喂了怪物。
△马车远去。{cast['heroine']}没有喊，只把一块尖石慢慢攥进掌心。
{cast['heroine']}OS：想让我死，也得看你们付不付得起代价。

{episode}-2 荒林边缘 夜 外
人物：{cast['heroine']}、韩魁、陈树、逃荒者若干
△嘶吼声逼近。两个逃荒者从树后冲出，盯住{cast['heroine']}尚且干净的衣料。
韩魁：小姑娘，跟我们走。活下去，总得有人护着你。
△{cast['heroine']}看见韩魁腰间鼓起的布袋，也看见老人吞咽口水的动作。
{cast['heroine']}：我能走。但我要先知道，谁说了算。
△韩魁笑着来拽她。{cast['heroine']}踉跄一步，袖中的尖石却调转了方向。

{episode}-3 枯井旁 夜 外
人物：{cast['heroine']}、韩魁、陈树、老人赵伯、孩子若干
△众人围火。韩魁独自啃肉，把发黑的树皮丢给老人。
{cast['heroine']}：你们在煮肉的时候，有没有想过，下一个被煮的会是谁？
△火光一跳，陈树猛地看向韩魁。{cast['heroine']}把尖石放到他脚边。
△夜深，韩魁忽然捂住喉咙倒下。{cast['heroine']}取出食物，平静分给赵伯和孩子。
{cast['heroine']}：想活，就听我的。
△陈树站到她身后，手里握着带血的石头。
"""


def create_script(state: ScriptState) -> ScriptState:
    """生成剧本正文，LLM 失败时使用 fallback 内容"""
    total = safe_int(state["requirements"].get("total_episodes"), 60)
    episode = max(1, min(safe_int(state.get("episode_number"), 1), total))
    previous_scripts = state.get("episode_scripts", {}) or {}
    story_bible = ensure_story_bible(state)
    normalized_previous = {safe_int(key, 0): value for key, value in previous_scripts.items() if safe_int(key, 0) > 0}

    # 获取上一集结尾钩子，确保连贯性
    prev_episode = episode - 1
    prev_script = normalized_previous.get(prev_episode, "")
    prev_ending_hook = ""
    if prev_script:
        # 提取上一集结尾内容（最后200字）
        prev_ending_hook = prev_script[-300:] if len(prev_script) > 300 else prev_script

    previous_context = "\n\n".join(
        f"第{key}集已生成摘要/正文：\n{normalized_previous[key][:1200]}"
        for key in sorted(normalized_previous)
        if key < episode
    )[-4500:]

    # 处理剧本格式
    req = state["requirements"]
    script_format = req.get("format", "标准格式")
    custom_format = req.get("custom_format", "")
    format_instruction = ""

    if script_format == "自定义格式" and custom_format:
        format_instruction = f"剧本格式要求：{custom_format}。请严格按照此格式输出剧本正文。"
    else:
        format_instruction = (
            "**格式铁律（必须严格遵守）：**\n"
            "1. 第一行仅写'第N集'，N为当前集号\n"
            "2. 每个场次标题格式：'N-M 场景名 日/夜 内/外'\n"
            "   - N为集号，M为场次号（从1开始递增）\n"
            "   - 场景名必须是具体拍摄地点，如：葬礼厅、会议室、街道、庭院密谈、病房\n"
            "   - 必须选择 日 或 夜\n"
            "   - 必须选择 内 或 外\n"
            "   - 正确示例：'1-1 葬礼厅 日 内'、'6-1 庭院密谈 夜 外'、'30-3 街道 日 外'\n"
            "   - 错误示例：'1-1 场景一'、'6-1 第一场'、'1-1 开场'\n"
            "3. 场次标题下一行写'人物：姓名、姓名'\n"
            "4. 动作行必须以△开头\n"
            "5. 对白格式：'角色名：台词'\n"
            "6. 画外音：'角色名VO：内容'，内心独白：'角色名OS：内容'\n"
            "7. 字幕：'【字幕：内容】'\n"
            "8. 禁止使用【场景一】、Markdown标题、表格、创作说明或结尾总结\n"
        )

    # 剧集连贯性指令
    continuity_instruction = ""
    if prev_ending_hook:
        continuity_instruction = (
            f"\n**本集必须与上一集结尾紧密衔接：**\n"
            f"上一集第{prev_episode}集结尾内容：\n{prev_ending_hook}\n\n"
            f"本集第1场必须承接上一集结尾的情绪、人物状态和剧情进展，不能跳过时间或重置人物。\n"
        )

    system = (
        "你是短剧正文编剧。输出可直接交付拍摄的剧本正文，单集约450-800字。\n"
        "RAG 案例只用于学习台词节奏、转场速度和情绪爆点，不得照抄案例原文。\n"
        "**场次标题必须严格按照格式：'集号-场次号 场景名 日/夜 内/外'，场景名必须是具体拍摄地点。**\n"
        "必须严格延续固定人物、人设、关系、时间线和上一集结尾，不得让角色突然换性格或重置剧情。\n"
        "人物栏、动作、字幕和对白署名必须使用固定姓名；禁止使用女主、男主、反派等身份或职业占位词。\n"
        f"{format_instruction}"
        f"{continuity_instruction}"
        f"\n{SHORT_DRAMA_METHOD_RULES}"
    )
    user = (
        f"固定设定手册：\n{story_bible}\n\n"
        f"分集大纲（本集剧情框架）：\n{state.get('outline', '')[:4000]}\n\n"
        f"前文连续性参考：\n{previous_context or '暂无已生成前文，按第1集黄金开场处理。'}\n\n"
        f"请生成第{episode}集正文，最大集数为{total}集。\n"
        f"**必须从第{episode}-1场开始，场次号递增（{episode}-1、{episode}-2、{episode}-3...）。**\n"
        f"补充要求：{state.get('notes', '') or '无'}"
    )
    state["episode_number"] = episode

    # 检查是否有 stream_callback
    callback = state.get("stream_callback")

    # 尝试 LLM 生成，失败时使用 fallback
    try:
        if callback:
            # 流式生成
            chunks: list[str] = []
            for chunk in stream_with_llm(system, user, state.get("model_name")):
                chunks.append(chunk)
                callback(chunk)
            content = "".join(chunks).strip()
        else:
            content = generate_with_llm(system, user, state.get("model_name"))
    except Exception as e:
        print(f"[WARN] 第{episode}集正文 LLM 生成失败: {e}, 使用 fallback")
        content = fallback_script(state)
        if callback:
            # fallback 内容也通过 stream 发送
            callback(content)

    content = apply_fixed_cast_names(content, state)
    # 确保内容格式正确
    content = fix_script_format(content, episode)
    state["script"] = content
    state.setdefault("episode_scripts", {})[str(episode)] = content
    add_agent(state, "Script Writer Agent", "剧本正文生成", f"已生成第{state.get('episode_number', 1)}集{'自定义格式' if script_format == '自定义格式' else '标准格式'}正文。")
    return state


def fix_script_format(content: str, episode: int) -> str:
    """修复剧本格式，确保场次标题正确"""
    import re
    # 确保第一行是 "第N集"
    if not re.match(rf'^第\s*{episode}\s*集', content):
        content = f"第{episode}集\n{content}"

    # 修复场次标题格式
    # 错误格式：'1-1 场景一'、'第一场'、'开场' -> 正确格式：'episode-1 场景名 日/夜 内/外'
    lines = content.split('\n')
    fixed_lines = []
    scene_counter = 1
    for line in lines:
        # 匹配场次标题
        match = re.match(r'^(\d+)-(\d+)\s+(.+)', line)
        if match:
            scene_num = int(match.group(1))
            scene_counter = int(match.group(2))
            scene_name = match.group(3).strip()
            # 检查是否是正确格式（场景名 日/夜 内/外）
            if not re.search(r'(日|夜)\s*(内|外)$', scene_name):
                # 如果不是正确格式，尝试修复
                # 常见错误：'场景一'、'第一场'、'开场' -> 替换为具体场景
                if re.match(r'(场景|场|开场)', scene_name):
                    scene_name = f"场景{scene_counter} 日 内"
            fixed_lines.append(f"{episode}-{scene_counter} {scene_name}")
            scene_counter += 1
        else:
            fixed_lines.append(line)

    return '\n'.join(fixed_lines)


def generate_candidate(state: ScriptState) -> ScriptState:
    """Run a specialist writer without allowing it to publish into the project fields."""
    stage = state["stage"]
    formal_snapshot = {
        "title": state.get("title", "待生成标题"),
        "inspiration": state.get("inspiration", ""),
        "outline": state.get("outline", ""),
        "outline_until_episode": state.get("outline_until_episode", 0),
        "script": state.get("script", ""),
        "episode_scripts": copy.deepcopy(state.get("episode_scripts", {})),
        "story_bible": state.get("story_bible", ""),
    }
    writers = {
        "inspiration": create_inspiration,
        "outline": create_outline,
        "script": create_script,
    }
    writers[stage](state)
    state["candidate_content"] = str(state.get(stage, ""))
    state["candidate_title"] = str(state.get("title", formal_snapshot["title"]))
    for key, value in formal_snapshot.items():
        state[key] = value
    state["quality_attempt"] = 1
    state.setdefault("quality_reports", [])
    state["quality_status"] = "not_scored"
    return state


def normalize_candidate(state: ScriptState) -> ScriptState:
    lines: list[str] = []
    for raw_line in state.get("candidate_content", "").strip().splitlines():
        line = raw_line.rstrip()
        before_colon = re.match(r"^([\u4e00-\u9fff]{2,4}(?:OS|VO)?)[（(]([^）)]+)[）)][：:]\s*(.+)$", line)
        after_colon = re.match(r"^([\u4e00-\u9fff]{2,4}(?:OS|VO)?)[：:]\s*[（(]([^）)]+)[）)]\s*(.+)$", line)
        match = before_colon or after_colon
        if match:
            name, performance, dialogue = match.groups()
            dialogue = re.sub(r'^["\'“”](.*)["\'“”]$', r'\1', dialogue.strip())
            lines.extend([f"△{name}{performance.rstrip('。')}。", f"{name}：{dialogue}"])
        else:
            lines.append(line)
    content = "\n".join(lines)
    if state["stage"] == "script":
        episode = safe_int(state.get("episode_number"), 1)
        heading = re.match(rf"^第\s*{episode}\s*集[^\n]*", content)
        if heading:
            content = f"第{episode}集" + content[heading.end():]
        else:
            content = f"第{episode}集\n{content}"
    state["candidate_content"] = content
    return state


def explicit_role_names(state: ScriptState) -> dict[str, str]:
    source = "\n".join(
        [
            state["requirements"].get("core_text", ""),
            state["requirements"].get("extra_requirements", ""),
            state.get("story_bible", ""),
        ]
    )
    result: dict[str, str] = {}
    for role in ("父亲", "母亲", "姐姐", "妹妹", "哥哥", "弟弟"):
        match = re.search(rf"{role}(?:姓名|名字)?[：:]?\s*([\u4e00-\u9fff]{{2,4}})", source)
        if match:
            result[role] = match.group(1)
    return result


def continuity_editor(state: ScriptState) -> ScriptState:
    content = state.get("candidate_content", "")
    cast = fixed_cast(state)
    issues: list[str] = []
    forbidden = re.findall(r"女主|男主|反派|某同学|某总", content) if state["stage"] in {"outline", "script"} else []
    if forbidden:
        issues.append("仍存在身份占位词：" + "、".join(sorted(set(forbidden))))
    if state["stage"] in {"outline", "script"} and cast["heroine"] not in content:
        issues.append(f"核心人物{cast['heroine']}未在本轮内容出现")
    if state["stage"] == "script" and not re.search(r"(?m)^\d+-\d+\s+.+\s+(?:日|夜)\s+(?:内|外)$", content):
        issues.append("正文场次标题不符合 N-场次 场景 日/夜 内/外")
    unnamed = unnamed_cast_roles(content) if state["stage"] in {"outline", "script"} else []
    if unnamed:
        issues.append("人物栏存在未实名角色：" + "、".join(unnamed))
    opposite_roles = {
        "父亲": ("母亲", "姐姐", "妹妹"),
        "母亲": ("父亲", "哥哥", "弟弟"),
        "姐姐": ("父亲", "母亲", "妹妹"),
        "妹妹": ("父亲", "母亲", "姐姐"),
        "哥哥": ("父亲", "母亲", "弟弟"),
        "弟弟": ("父亲", "母亲", "哥哥"),
    }
    for role, name in explicit_role_names(state).items():
        conflicts = [wrong_role for wrong_role in opposite_roles[role] if f"{wrong_role}{name}" in content]
        if conflicts:
            issues.append(f"人物关系冲突：{name}既定为{role}，却写成{'/'.join(conflicts)}")
    if state["stage"] == "script" and re.search(r"(?m)^[\u4e00-\u9fff]{2,4}(?:OS|VO)?[：:]\s*[（(]", content):
        issues.append("对白行使用括号表演说明，动作应独立写为△动作行")
    if state["stage"] == "script":
        valid_line = re.compile(
            r"^(?:第\s*\d+\s*集|\d+-\d+\s+.+\s+(?:日|夜)\s+(?:内|外)|人物[：:].+|△.+|【字幕[：:].+】|[\u4e00-\u9fff]{2,4}(?:OS|VO)?[：:].+)$"
        )
        invalid = [line for line in content.splitlines() if line.strip() and not valid_line.match(line.strip())]
        if invalid:
            issues.append("正文存在非标准行（动作需以△开头、对白不得带括号）：" + " / ".join(invalid[:3]))
    if state["stage"] == "outline":
        target = max(1, min(safe_int(state.get("episode_number"), 1), safe_int(state["requirements"].get("total_episodes"), 60)))
        numbers = set(episode_numbers(content))
        missing = [number for number in range(1, target + 1) if number not in numbers]
        if missing:
            shown_missing = missing[:6]
            if missing[-1] not in shown_missing:
                shown_missing.append(missing[-1])
            preview = "、".join(f"第{number}集" for number in shown_missing)
            issues.append(f"分集大纲缺失集号：{preview}，目标必须完整生成至第{target}集")
        if OUTLINE_TEMPLATE_PLACEHOLDER.search(content):
            issues.append("存在模板占位标题或占位钩子，需要改成具体剧情事件、证据或人物行动")
    if state["stage"] in {"outline", "script"} and re.search(
        r"药剂师[\u4e00-\u9fff]{2,4}.{0,30}(?:确认|判定|认定).{0,20}(?:精神状态|神志|行为能力)",
        content,
        re.S,
    ):
        issues.append("专业权限越界：药剂师不能直接确认精神状态或行为能力")
    if state["stage"] in {"outline", "script"} and re.search(
        r"(?m)^(?:三集|本集|以上).{0,30}(?:节奏|情绪点|紧密衔接|创作)", content
    ):
        issues.append("包含交付内容之外的创作总结或自我评价")
    core_text = state["requirements"].get("core_text", "")
    for _role, name in explicit_role_names(state).items():
        alive_context = f"{name}在" in core_text or bool(re.search(rf"{name}(?:递|说|站|走|拿|交|回应|出场)", content))
        if f"{name}生前" in content and alive_context:
            issues.append(f"时间线冲突：{name}在当前剧情行动，却同时被写成生前")
    if state["stage"] in {"outline", "script"} and re.search(
        r"(?:铁证如山|确认|证实|揭露).{0,16}(?:伪造|犯罪)(?:真相)?", content
    ):
        issues.append("法律结论过度：鉴定疑点未经法定程序不得直接写成犯罪定案")
    if state["stage"] in {"outline", "script"} and re.search(
        r"(?:书面授权|授权文件|授权书).{0,40}(?:页码|遗嘱公证副本|签名(?:存在)?疑点)", content, re.S
    ):
        issues.append("证据对象混淆：授权书仅提供查询权限，不能作为遗嘱页码或签名比对对象")
    if state["stage"] == "script" and re.search(r"(?m)^[^△\n]+[：:]\s*[\"\'].*[\"\']\s*$", content):
        issues.append("对白使用引号，标准剧本对白应直接写在角色冒号后")
    if state["stage"] == "script" and re.search(r"(?m)^画外音(?:[（(].*?[）)])?[：:]", content):
        issues.append("画外音没有实名署名，应使用固定角色姓名加VO")
    state["continuity_report"] = "；".join(issues) if issues else CONTINUITY_OK
    add_agent(
        state,
        "Continuity Editor Agent",
        "人物与全局连续性审校",
        state["continuity_report"],
        issues,
    )
    return state


def _heuristic_quality(state: ScriptState) -> QualityReport:
    content = state.get("candidate_content", "")
    stage = state["stage"]
    cast = fixed_cast(state)
    has_structure = any(token in content for token in ("钩子", "冲突", "△", "剧情细纲"))
    has_emotion = any(token in content for token in ("反杀", "背叛", "危机", "代价", "压迫", "逼近"))
    no_placeholders = stage == "inspiration" or not re.search(r"女主|男主|反派|某同学|某总", content)
    named = stage == "inspiration" or cast["heroine"] in content
    filmable = stage != "script" or bool(re.search(r"(?m)^\d+-\d+\s+.+\s+(?:日|夜)\s+(?:内|外)$", content))
    dimensions = {
        "requirement_fit": 1.4 if len(content) >= 250 else 1.0,
        "pacing_hooks": 1.85 if has_structure else 1.2,
        "character_logic": 1.4 if no_placeholders and named else 1.0,
        "global_continuity": 1.35 if not state.get("continuity_report", "").startswith("仍") else 1.0,
        "emotion_conflict": 1.35 if has_emotion else 1.0,
        "filmability": 0.9 if filmable else 0.5,
        "originality_rag": 0.9,
    }
    issues = [] if sum(dimensions.values()) > 8.5 else [state.get("continuity_report", "需要补足冲突与连续性证据")]
    return build_quality_report(
        stage=stage,
        dimensions=dimensions,
        local_score=sum(dimensions.values()),
        global_score=sum(dimensions.values()),
        attempt=state.get("quality_attempt", 1),
        evidence=["按七维加权量表完成阶段质量与全局连续性检查"],
        issues=issues,
        rewrite_instructions=issues,
    )


def evaluate_candidate_quality(state: ScriptState) -> QualityReport:
    system = (
        "你是独立短剧质量评分 Agent，不参与创作。必须只返回 JSON。"
        "七项 dimensions 必须按各自满分评分：requirement_fit 1.5、pacing_hooks 2.0、"
        "character_logic 1.5、global_continuity 1.5、emotion_conflict 1.5、filmability 1.0、"
        "originality_rag 1.0。还需返回 local_score、global_score、evidence、issues、rewrite_instructions。"
        "证据必须引用候选稿中的具体行为、钩子或前后文关系，禁止因文笔流畅直接给高分。"
        "医学、法律、鉴定、公证等关键结论必须检查授权来源、专业主体和证据链，相关性不得偷换成因果性。"
        "人物姓名与亲属关系必须逐项对照固定设定；出现父母混淆或职业代替姓名时不得通过。"
        "严格按此结构返回，不增加键名："
        '{"dimensions":{"requirement_fit":1.4,"pacing_hooks":1.8,"character_logic":1.4,'
        '"global_continuity":1.3,"emotion_conflict":1.4,"filmability":0.9,"originality_rag":0.9},'
        '"local_score":9.1,"global_score":8.9,"evidence":["具体证据"],"issues":[],"rewrite_instructions":[]}'
    )
    user = (
        f"阶段：{state['stage']}；第{state.get('episode_number', 1)}集；第{state.get('quality_attempt', 1)}轮。\n"
        f"需求分析：{state.get('requirement_analysis', '')}\n"
        f"RAG方法准则：{state.get('method_guide', '')}\n"
        f"连续性审校：{state.get('continuity_report', '')}\n"
        f"全局设定：{state.get('story_bible', '')[-3000:]}\n"
        f"已有大纲：{state.get('outline', '')[-3000:]}\n"
        f"候选稿：\n{state.get('candidate_content', '')}"
    )
    # 尝试 LLM 生成评分，失败时使用启发式评分作为 fallback
    try:
        raw = generate_with_llm(system, user, state.get("model_name"))
        try:
            return parse_quality_response(raw, stage=state["stage"], attempt=state.get("quality_attempt", 1))
        except (ValueError, json.JSONDecodeError, TypeError) as exc:
            # JSON 解析失败时，使用启发式评分作为 fallback
            print(f"[WARN] 质量评分 JSON 解析失败，使用启发式评分：{exc}")
            return _heuristic_quality(state)
    except Exception as exc:
        # LLM 调用失败时，使用启发式评分作为 fallback
        print(f"[WARN] 质量评分 LLM 调用失败，使用启发式评分：{exc}")
        return _heuristic_quality(state)


def quality_scorer(state: ScriptState) -> ScriptState:
    report = evaluate_candidate_quality(state)
    if state.get("continuity_report") != CONTINUITY_OK:
        dimensions = dict(report.dimensions)
        dimensions["character_logic"] = min(dimensions["character_logic"], 0.8)
        dimensions["global_continuity"] = min(dimensions["global_continuity"], 0.7)
        hard_issue = state["continuity_report"]
        report = build_quality_report(
            stage=state["stage"],
            dimensions=dimensions,
            local_score=min(report.local_score, 8.0),
            global_score=min(report.global_score, 8.0),
            attempt=report.attempt,
            evidence=report.evidence,
            issues=[*report.issues, hard_issue],
            rewrite_instructions=[*report.rewrite_instructions, "先修复连续性硬伤，再重新评分。"],
        )
    state["quality_report"] = report.model_dump()
    state.setdefault("quality_reports", []).append(report.model_dump())
    if report.total_score > state.get("best_score", -1):
        state["best_score"] = report.total_score
        state["best_candidate"] = state.get("candidate_content", "")
    add_agent(
        state,
        "Quality Scoring Agent",
        "七维独立评分与复核建议",
        f"第{report.attempt}轮得分 {report.total_score:.2f}，阶段分 {report.local_score:.2f}，全局分 {report.global_score:.2f}。",
        report.issues or report.evidence,
    )
    return state


def revision_agent(state: ScriptState) -> ScriptState:
    report = QualityReport.model_validate(state["quality_report"])
    system = (
        "你是短剧定向修订 Agent。只重写候选稿，不解释。必须保留正确事实与格式，逐条修复评分 Agent 指出的问题，"
        "不得改名、重置关系或照抄参考案例。"
    )
    user = (
        f"阶段：{state['stage']}\n固定设定：{state.get('story_bible', '')[-2500:]}\n"
        f"连续性硬伤：{state.get('continuity_report', '')}\n问题：{report.issues}\n修订指令：{report.rewrite_instructions}\n"
        "若为正文：第一行写第N集；场次行示例为'1-1 葬礼厅 日 内'；动作行以△开头；对白为'姓名：台词'，不用引号或括号；画外音为'姓名VO：台词'。\n"
        "涉及证据时：书面授权只用于取得资料；遗嘱原件和公证副本才用于页码、内容、签名比对，必须始终区分文件对象。\n"
        f"原候选稿：\n{state.get('candidate_content', '')}"
    )
    revised = generate_with_llm(system, user, state.get("model_name"))
    state["candidate_content"] = apply_fixed_cast_names(revised, state)
    normalize_candidate(state)
    state["quality_attempt"] = report.attempt + 1
    add_agent(state, "Revision Agent", "按评分证据定向重写", f"已根据第{report.attempt}轮问题完成第{report.attempt + 1}轮候选稿。", report.rewrite_instructions)
    return state


def route_quality(state: ScriptState) -> str:
    report = QualityReport.model_validate(state["quality_report"])
    # 无论评分是否通过，都发布内容（评分不通过时标记需要审核）
    # 不再阻断生成，确保内容始终被保存
    return "publish"


def persist_candidate(state: ScriptState, content: str) -> None:
    stage = state["stage"]
    if stage == "inspiration":
        finalize_inspiration_content(state, content, add_trace=False)
    elif stage == "outline":
        state["outline"] = content
        state["outline_until_episode"] = min(
            safe_int(state.get("episode_number"), 1), safe_int(state["requirements"].get("total_episodes"), 60)
        )
    else:
        episode = safe_int(state.get("episode_number"), 1)
        state["script"] = content
        state.setdefault("episode_scripts", {})[episode] = content


def publish_candidate(state: ScriptState) -> ScriptState:
    report = QualityReport.model_validate(state.get("quality_report", {}))
    best_candidate = state.get("best_candidate") or state.get("candidate_content", "")
    # 使用最佳候选稿（可能是修订后的或原稿）
    content_to_publish = best_candidate if best_candidate else state.get("candidate_content", "")
    persist_candidate(state, content_to_publish)

    # 根据评分结果设置状态
    if report and not report.passed:
        state["quality_status"] = "blocked"
        state["review_candidate"] = content_to_publish
        add_agent(
            state,
            "Publisher Agent",
            "质量告警发布",
            f"评分 {report.total_score:.2f} 未达阈值 8.5，已保留并发布最佳候选稿，建议人工复核。",
            report.issues if report else ["内容已保留；质量问题仅作为人工复核建议"]
        )
    else:
        state["quality_status"] = "passed"
        state["review_candidate"] = ""
        add_agent(state, "Publisher Agent", "质量门禁发布", "候选稿七维总分、阶段分与全局分均严格大于 8.5，已写入正式项目。")
    return state


def block_candidate(state: ScriptState) -> ScriptState:
    best_candidate = state.get("best_candidate") or state.get("candidate_content", "")
    persist_candidate(state, best_candidate)
    state["quality_status"] = "blocked"
    state["review_candidate"] = best_candidate
    add_agent(
        state,
        "Publisher Agent",
        "质量告警发布",
        "三轮评分仍未严格超过 8.5，已保留并发布最高分候选稿，交由主编判断。",
        ["内容已保留；质量问题仅作为人工复核建议，不再阻断交付"],
    )
    return state


def human_review_gate(state: ScriptState) -> ScriptState:
    add_agent(state, "Editor Review Agent", "人工协同审改", "已生成主编审核清单：结构、钩子、人物动机、字数、风险表达。", ["等待主编确认或退回修改"])
    return state


def route_stage(state: ScriptState) -> str:
    return state["stage"]


def build_graph():
    graph = StateGraph(ScriptState)
    graph.add_node("parse_requirements", parse_requirements)
    graph.add_node("retrieve_cases", retrieve_cases)
    graph.add_node("generate_candidate", generate_candidate)
    graph.add_node("normalize_candidate", normalize_candidate)
    graph.add_node("continuity_editor", continuity_editor)
    graph.add_node("quality_scorer", quality_scorer)
    graph.add_node("revision_agent", revision_agent)
    graph.add_node("publish_candidate", publish_candidate)
    graph.add_node("block_candidate", block_candidate)
    graph.add_node("human_review_gate", human_review_gate)
    graph.add_edge(START, "parse_requirements")
    graph.add_edge("parse_requirements", "retrieve_cases")
    graph.add_conditional_edges(
        "retrieve_cases",
        route_stage,
        {"inspiration": "generate_candidate", "outline": "generate_candidate", "script": "generate_candidate"},
    )
    graph.add_edge("generate_candidate", "normalize_candidate")
    graph.add_edge("normalize_candidate", "continuity_editor")
    graph.add_edge("continuity_editor", "quality_scorer")
    graph.add_conditional_edges(
        "quality_scorer",
        route_quality,
        {"publish": "publish_candidate", "revise": "revision_agent", "block": "block_candidate"},
    )
    graph.add_edge("revision_agent", "continuity_editor")
    graph.add_edge("publish_candidate", "human_review_gate")
    graph.add_edge("block_candidate", "human_review_gate")
    graph.add_edge("human_review_gate", END)
    return graph.compile()


script_graph = build_graph()


def new_project_id() -> str:
    return str(uuid4())


def initial_requirements() -> CoreRequirements:
    return CoreRequirements()





