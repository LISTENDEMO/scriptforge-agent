# Episode Folding Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Render outlines and scripts as collapsible per-episode documents and standardize generated screenplay formatting.

**Architecture:** Keep API storage backward compatible and add a pure TypeScript parser between raw model text and React presentation. Reuse one episode-document component for outline and script views, while tightening Python prompts and fallback output at the generation boundary.

**Tech Stack:** React 19, TypeScript, Vite, Playwright, FastAPI, LangGraph, pytest

---

### Task 1: Episode parser

**Files:**
- Create: `frontend/src/episodeParser.ts`
- Create: `frontend/src/episodeParser.test.ts`

- [ ] Write tests for Arabic and Chinese episode headings, preambles, and unparseable fallback content.
- [ ] Run the parser test and verify it fails because the module is missing.
- [ ] Implement `parseEpisodes` as a pure function with stable source ordering.
- [ ] Run the parser test and verify all cases pass.

### Task 2: Collapsible episode document

**Files:**
- Create: `frontend/src/EpisodeDocument.tsx`
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/styles.css`
- Modify: `frontend/e2e/workbench.spec.ts`

- [ ] Add Playwright assertions for episode cards and expand/collapse controls.
- [ ] Run Playwright and verify the new assertions fail against the current raw `<pre>` view.
- [ ] Implement accessible per-episode `<details>` cards with expand-all and collapse-all commands.
- [ ] Use the component in outline and script pages without changing API payloads.
- [ ] Run Playwright and verify desktop and mobile behavior.

### Task 3: Generation format contract

**Files:**
- Modify: `backend/app/agent.py`
- Modify: `backend/tests/test_api.py`

- [ ] Tighten backend tests to require `N-N 场景 日/夜 内/外`, `人物：`, and `△` action lines.
- [ ] Run pytest and verify the existing fallback format fails the new contract.
- [ ] Update outline and script prompts plus fallback output to the approved format.
- [ ] Run the backend suite and verify it passes.

### Task 4: Final verification

**Files:**
- Verify only.

- [ ] Run frontend parser tests, lint, and production build.
- [ ] Run backend pytest suite.
- [ ] Run Playwright desktop and mobile tests.
- [ ] Inspect browser screenshots and console output for layout regressions.
