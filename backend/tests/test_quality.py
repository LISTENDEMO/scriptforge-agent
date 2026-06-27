import json

from app.quality import QUALITY_THRESHOLD, build_quality_report, parse_quality_response


def test_quality_gate_is_strictly_greater_than_eight_point_five():
    report = build_quality_report(
        stage="script",
        dimensions={
            "requirement_fit": 1.3,
            "pacing_hooks": 1.7,
            "character_logic": 1.2,
            "global_continuity": 1.2,
            "emotion_conflict": 1.3,
            "filmability": 0.9,
            "originality_rag": 0.9,
        },
        attempt=1,
    )

    assert QUALITY_THRESHOLD == 8.5
    assert report.total_score == 8.5
    assert report.passed is False


def test_quality_report_passes_only_above_threshold_and_keeps_local_global_scores():
    report = build_quality_report(
        stage="outline",
        dimensions={
            "requirement_fit": 1.4,
            "pacing_hooks": 1.8,
            "character_logic": 1.4,
            "global_continuity": 1.3,
            "emotion_conflict": 1.4,
            "filmability": 0.9,
            "originality_rag": 0.9,
        },
        local_score=9.1,
        global_score=8.7,
        attempt=2,
    )

    assert report.total_score == 9.1
    assert report.local_score == 9.1
    assert report.global_score == 8.7
    assert report.passed is True


def test_parse_quality_response_accepts_fenced_json_and_clamps_dimensions():
    raw = "```json\n" + json.dumps(
        {
            "dimensions": {
                "requirement_fit": 99,
                "pacing_hooks": 1.8,
                "character_logic": 1.4,
                "global_continuity": 1.3,
                "emotion_conflict": 1.4,
                "filmability": 0.9,
                "originality_rag": 0.9,
            },
            "local_score": 9.2,
            "global_score": 8.8,
            "evidence": ["开场冲突明确"],
            "issues": [],
            "rewrite_instructions": [],
        },
        ensure_ascii=False,
    ) + "\n```"

    report = parse_quality_response(raw, stage="script", attempt=1)

    assert report.dimensions["requirement_fit"] == 1.5
    assert report.passed is True
    assert report.evidence == ["开场冲突明确"]


def test_parse_quality_response_accepts_dimension_objects_and_evidence_mapping():
    raw = json.dumps({
        "dimensions": {
            "requirement_fit": {"score": 1.4, "evidence": "硬约束完整"},
            "pacing_hooks": {"score": 1.8},
            "character_logic": {"score": 1.4},
            "global_continuity": {"score": 1.3},
            "emotion_conflict": {"score": 1.4},
            "filmability": {"score": 0.9},
            "originality_rag": {"score": 0.9},
        },
        "local_score": 9.1,
        "global_score": 8.9,
        "evidence": {"requirement_fit": "硬约束完整", "pacing_hooks": "集尾改变处境"},
        "issues": [],
        "rewrite_instructions": [],
    }, ensure_ascii=False)

    report = parse_quality_response(raw, stage="outline", attempt=1)

    assert report.total_score == 9.1
    assert report.evidence == ["硬约束完整", "集尾改变处境"]


def test_parse_quality_response_rejects_missing_dimension_contract():
    raw = json.dumps({"local_score": 9.2, "global_score": 9.1, "dimensions": {}})

    try:
        parse_quality_response(raw, stage="script", attempt=1)
    except ValueError as error:
        assert "seven dimensions" in str(error)
    else:
        raise AssertionError("missing rubric must not become a zero-score report")
