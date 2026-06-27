import json
import re
from typing import Mapping

from .schemas import GenerationStage, QualityReport

QUALITY_THRESHOLD = 8.5
MAX_QUALITY_ATTEMPTS = 3

DIMENSION_WEIGHTS = {
    "requirement_fit": 1.5,
    "pacing_hooks": 2.0,
    "character_logic": 1.5,
    "global_continuity": 1.5,
    "emotion_conflict": 1.5,
    "filmability": 1.0,
    "originality_rag": 1.0,
}


def _clamp(value: object, maximum: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return round(max(0.0, min(maximum, number)), 2)


def build_quality_report(
    *,
    stage: GenerationStage,
    dimensions: Mapping[str, object],
    attempt: int,
    local_score: object | None = None,
    global_score: object | None = None,
    evidence: list[str] | None = None,
    issues: list[str] | None = None,
    rewrite_instructions: list[str] | None = None,
) -> QualityReport:
    normalized = {
        name: _clamp(dimensions.get(name, 0), maximum)
        for name, maximum in DIMENSION_WEIGHTS.items()
    }
    total = round(sum(normalized.values()), 2)
    local = _clamp(total if local_score is None else local_score, 10)
    global_value = _clamp(total if global_score is None else global_score, 10)
    # The weighted rubric is authoritative; local/global scores expose the two review lenses.
    return QualityReport(
        stage=stage,
        total_score=total,
        local_score=local,
        global_score=global_value,
        dimensions=normalized,
        evidence=evidence or [],
        issues=issues or [],
        rewrite_instructions=rewrite_instructions or [],
        attempt=attempt,
        passed=total > QUALITY_THRESHOLD and local > QUALITY_THRESHOLD and global_value > QUALITY_THRESHOLD,
    )


def _repair_json(raw_json: str) -> str:
    """尝试修复常见的 JSON 格式问题"""
    # 移除可能的前后缀文本
    repaired = raw_json.strip()

    # 修复缺少逗号的情况（在 } 或 ] 后面直接跟着 { 或 [ 或 "）
    repaired = re.sub(r'([}\]])\s*([{\["])', r'\1,\2', repaired)

    # 修复缺少引号的键名
    repaired = re.sub(r'([{,]\s*)([a-zA-Z_][a-zA-Z0-9_]*)(\s*:)', r'\1"\2"\3', repaired)

    # 修复多余的转义
    repaired = repaired.replace('\\n', '\n').replace('\\t', '\t')

    # 修复中文引号混用
    repaired = repaired.replace('"', '"').replace('"', '"')
    repaired = repaired.replace("'", "'").replace("'", "'")

    # 尝试截取有效的 JSON 对象
    # 找到第一个 { 和最后一个 }
    start = repaired.find('{')
    end = repaired.rfind('}')
    if start != -1 and end != -1 and end > start:
        repaired = repaired[start:end + 1]

    return repaired


def _extract_dimensions_from_text(text: str) -> dict[str, float]:
    """从文本中尝试提取评分维度"""
    dimensions = {}
    for name in DIMENSION_WEIGHTS:
        # 尝试匹配 "name: value" 或 "name = value"
        pattern = rf'{name}[：:\s]*[=]?\s*([\d.]+)'
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            dimensions[name] = float(match.group(1))
        else:
            # 尝试匹配中文名称
            chinese_names = {
                "requirement_fit": "需求契合",
                "pacing_hooks": "节奏钩子",
                "character_logic": "人物逻辑",
                "global_continuity": "全局连续",
                "emotion_conflict": "情绪冲突",
                "filmability": "可拍性",
                "originality_rag": "原创合规",
            }
            cn_name = chinese_names.get(name, name)
            pattern = rf'{cn_name}[：:\s]*[=]?\s*([\d.]+)'
            match = re.search(pattern, text)
            if match:
                dimensions[name] = float(match.group(1))
    return dimensions


def parse_quality_response(raw: str, *, stage: GenerationStage, attempt: int) -> QualityReport:
    match = re.search(r"\{[\s\S]*\}", raw or "")
    if not match:
        raise ValueError("quality agent did not return JSON")

    raw_json = match.group(0)

    # 第一次尝试直接解析
    try:
        payload = json.loads(raw_json)
    except json.JSONDecodeError:
        # 尝试修复后解析
        repaired_json = _repair_json(raw_json)
        try:
            payload = json.loads(repaired_json)
        except json.JSONDecodeError as e:
            # 尝试从文本中提取维度
            dimensions = _extract_dimensions_from_text(raw)
            if len(dimensions) >= 4:  # 至少提取到一半维度
                # 补充缺失的维度
                for name in DIMENSION_WEIGHTS:
                    if name not in dimensions:
                        dimensions[name] = 0.9  # 默认值
                return build_quality_report(
                    stage=stage,
                    dimensions=dimensions,
                    attempt=attempt,
                    evidence=["从非标准响应中提取评分"],
                    issues=[f"JSON 解析失败：{e}，已从文本提取评分"],
                    rewrite_instructions=["建议人工复核评分结果"],
                )
            raise ValueError(f"无法解析 JSON 且无法提取足够维度：{e}") from e

    raw_dimensions = payload.get("dimensions", {})
    if not isinstance(raw_dimensions, dict):
        # dimensions 可能是字符串或其他类型，尝试转换
        if isinstance(raw_dimensions, str):
            try:
                raw_dimensions = json.loads(raw_dimensions)
            except json.JSONDecodeError:
                raw_dimensions = {}
        else:
            raw_dimensions = {}

    # 检查是否包含所有必需维度
    missing_dims = [name for name in DIMENSION_WEIGHTS if name not in raw_dimensions]
    if missing_dims:
        # 尝试从其他字段提取
        for name in missing_dims:
            if name in payload:
                raw_dimensions[name] = payload[name]

    if any(name not in raw_dimensions for name in DIMENSION_WEIGHTS):
        raise ValueError(f"quality response must include seven dimensions; missing: {missing_dims}")

    dimensions = {
        name: value.get("score", value.get("value", 0)) if isinstance(value, dict) else value
        for name, value in raw_dimensions.items()
    }

    # 处理 evidence 可能的各种格式
    raw_evidence = payload.get("evidence", [])
    if isinstance(raw_evidence, dict):
        evidence = list(raw_evidence.values())
    elif isinstance(raw_evidence, str):
        evidence = [raw_evidence]
    else:
        evidence = raw_evidence

    # 处理 issues 和 rewrite_instructions
    def normalize_list(value):
        if isinstance(value, dict):
            return list(value.values())
        elif isinstance(value, str):
            return [value] if value.strip() else []
        elif isinstance(value, list):
            return value
        return []

    return build_quality_report(
        stage=stage,
        dimensions=dimensions,
        local_score=payload.get("local_score"),
        global_score=payload.get("global_score"),
        evidence=[str(item) for item in evidence if item],
        issues=[str(item) for item in normalize_list(payload.get("issues", [])) if item],
        rewrite_instructions=[str(item) for item in normalize_list(payload.get("rewrite_instructions", [])) if item],
        attempt=attempt,
    )

