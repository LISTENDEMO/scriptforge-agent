# Multi-Agent Quality Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a real LangGraph specialist-agent workflow with evidence-based scoring, revision loops, strict 8.5 publication gating, and project-wide quality control.

**Architecture:** Move quality contracts into a focused backend module and enrich ScriptState with candidate, methodology, continuity, score, attempt, and report fields. Stage writers produce candidates; independent continuity, scoring, and revision nodes loop conditionally before a publisher commits approved content.

**Tech Stack:** Python, LangGraph, Pydantic, FastAPI, React 19, TypeScript, Playwright, pytest

---

### Task 1: Quality domain contract

**Files:**
- Create: `backend/app/quality.py`
- Modify: `backend/app/schemas.py`
- Test: `backend/tests/test_quality.py`

- [ ] Write failing tests for score parsing, strict threshold, fallback rubric, and report serialization.
- [ ] Run focused tests and confirm failures are caused by missing quality APIs.
- [ ] Implement typed quality dimensions and robust JSON extraction.
- [ ] Re-run focused tests.

### Task 2: Specialist Agent graph

**Files:**
- Modify: `backend/app/agent.py`
- Test: `backend/tests/test_multi_agent_graph.py`

- [ ] Write failing graph tests proving independent nodes, low-score revision, high-score publication, and three-attempt blocking.
- [ ] Split candidate generation from publication.
- [ ] Add requirement-analysis, RAG-method, continuity, scoring, revision, publisher and human-review nodes.
- [ ] Add conditional score routing and persist each Agent result.
- [ ] Run graph and API tests.

### Task 3: API persistence and streaming

**Files:**
- Modify: `backend/app/main.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/tests/test_api.py`

- [ ] Add failing API assertions for quality reports and status.
- [ ] Persist quality state across project loads and generations.
- [ ] Stream only approved formal content while returning progress and quality metadata.
- [ ] Run backend suite and generation evals.

### Task 4: Quality UI

**Files:**
- Modify: `frontend/src/types.ts`
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/styles.css`
- Modify: `frontend/e2e/workbench.spec.ts`

- [ ] Add failing Playwright assertions for quality score, dimensions, attempts and Agent loop trace.
- [ ] Implement the quality panel using existing editorial visual language.
- [ ] Verify desktop and mobile layouts.

### Task 5: Real generation audit

**Files:**
- Create: `backend/evals/quality_audit.py`
- Create: `backend/evals/quality_audit_report.md`

- [ ] Generate inspiration, outline and one screenplay episode through the live graph.
- [ ] Verify score exceeds 8.5 and formal output is withheld otherwise.
- [ ] Inspect names, scene syntax, continuity, dialogue, actionability and hooks.
- [ ] Record concrete defects, apply corrections, and rerun the full test suite.
