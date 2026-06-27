# Live Agent Chain Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep every generated outline and script visible even when quality checks fail, while exposing the real LangGraph execution path as a live animated chain.

**Architecture:** Quality scoring remains a real three-pass advisory workflow, but the highest-scoring candidate is always committed to the project; a low score produces a human-review warning instead of deleting generated work. The streaming API emits a stage plan followed by real node-completion events collected from LangGraph state transitions, and React renders those events as a vertical execution chain with queued, running, completed, and warning states.

**Tech Stack:** FastAPI, LangGraph, Pydantic, pytest, React 19, TypeScript, CSS animations, Playwright.

---

### Task 1: Make quality review non-destructive

**Files:**
- Modify: `backend/app/agent.py`
- Test: `backend/tests/test_multi_agent_graph.py`

- [ ] **Step 1: Replace the old blocking test with a failing advisory-publication test**

Assert that three low-scoring attempts leave `quality_status == "blocked"` as a warning, but publish `best_candidate` into `script` and `episode_scripts[1]` instead of retaining the old formal content.

- [ ] **Step 2: Run the focused test and verify it fails**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_multi_agent_graph.py -k "low_scoring" -v`

Expected: FAIL because `block_candidate` currently preserves the old formal content.

- [ ] **Step 3: Extract candidate persistence and reuse it for pass and warning paths**

Add a helper that writes inspiration, outline, or script candidates into their formal fields. `publish_candidate` uses the current candidate; `block_candidate` uses `best_candidate`, keeps the quality warning and review candidate, and records that content was published for editor review.

- [ ] **Step 4: Run graph tests**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_multi_agent_graph.py -v`

Expected: all tests pass.

### Task 2: Stream actual Agent progress

**Files:**
- Modify: `backend/app/main.py`
- Modify: `backend/tests/test_api.py`

- [ ] **Step 1: Write failing API-stream tests**

Add tests asserting that `stream_stage` emits an `agent_plan` event before work, emits `agent_progress` events before `done`, and still returns a project containing low-scoring generated content.

- [ ] **Step 2: Run the focused API tests and verify they fail**

Run: `.venv\Scripts\python.exe -m pytest backend/tests/test_api.py -k "agent_progress or outline_stream" -v`

Expected: FAIL because the stream currently only emits start/meta/chunk/done.

- [ ] **Step 3: Add a progress callback to `run_stage`**

Execute LangGraph with state streaming, compare appended `agents` after every graph update, and invoke the progress callback for each real completed node. Preserve the existing outline token callback.

- [ ] **Step 4: Add NDJSON execution events**

Emit a stage-specific node plan and normalized progress payloads containing `name`, `role`, `status`, `summary`, `findings`, and sequence. Mark the next queued node as running in the client; do not introduce artificial sleeps.

- [ ] **Step 5: Run backend tests**

Run: `.venv\Scripts\python.exe -m pytest backend/tests -q`

Expected: all tests pass.

### Task 3: Render the animated execution chain

**Files:**
- Modify: `frontend/src/api.ts`
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/styles.css`
- Modify: `frontend/e2e/app.spec.ts`

- [ ] **Step 1: Extend stream event types**

Add typed `agent_plan` and `agent_progress` events and a local execution-node model with `queued`, `running`, `done`, and `warning` states.

- [ ] **Step 2: Feed stream events into page state**

Reset the chain when generation starts, populate queued nodes from the plan, update nodes from real backend events, preserve the finished chain after `done`, and mark the next queued node as running.

- [ ] **Step 3: Replace the static five-row trace**

Render a compact vertical chain in the existing side desk: stable icon rail, animated connector pulse for the running node, concise summaries, expandable findings, and a clear quality-warning state that says the content remains available for manual review.

- [ ] **Step 4: Add restrained motion and accessibility**

Use transform/opacity animation only, keep layout dimensions stable, provide text status labels, and disable nonessential animation under `prefers-reduced-motion`.

- [ ] **Step 5: Add Playwright coverage**

Verify the chain appears during a streamed generation, completed nodes remain visible, and generated content is still present after a quality warning.

- [ ] **Step 6: Run frontend checks**

Run: `npm run lint && npm run build && npm run test:e2e`

Expected: lint, TypeScript build, and Playwright all pass.

### Task 4: End-to-end verification

**Files:**
- Modify only if verification exposes a defect.

- [ ] **Step 1: Run the complete backend suite**

Run: `.venv\Scripts\python.exe -m pytest backend/tests -q`

- [ ] **Step 2: Run complete frontend checks**

Run: `npm run lint && npm run build && npm run test:e2e` from `frontend`.

- [ ] **Step 3: Verify the live app**

Generate an outline in the browser, confirm token streaming and real node transitions are visible, and confirm the outline remains after scoring and human-review handoff.

