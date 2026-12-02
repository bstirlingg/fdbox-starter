# Forward Deployed in a Box — Build Plan (Cursor)

> **What** to build is in `PROJECT_BRIEF.md`. This file covers the **order**, the **prompts to paste into Cursor** and the checks for when each phase is **done**.

---

## How to drive Cursor on this project

1. **One phase per chat.** Start a fresh Agent chat for each phase and @-mention `@PROJECT_BRIEF.md` and `@BUILD_PLAN.md`. Fresh context means fewer wandering edits.
2. **Plan, then build.** Use Plan mode, or say *"propose a plan (files, functions, tests); don't write code yet"*. Review the plan, push back, then approve.
3. **Make it run its own tests.** End prompts with *"run the tests and fix until green"*. Watch for Cursor weakening a test to get it passing.
4. **Commit after every green phase:** `git commit` + `git tag phase-N`. Cheap rollback if a later chat wrecks something.
5. **Pick models by job.** Use the strongest model for planning, entity resolution, MCP security and evals; a faster one for UI boilerplate.
6. **You must be able to explain every file you'd be quizzed on.** After each phase, ask Cursor *"walk me through this like I'm being interviewed on it, then quiz me with 5 hard questions"*.
7. **Keep `docs/engagement/decision-log.md` going.** One line per real decision. It becomes your ADRs in Phase 8.
8. **You write the engagement documents.** Cursor gives templates and critique; it doesn't author them. That writing is the part that shows *you*.
9. **Cost control.** Iterate on a small, cheap model and set a spend limit in your provider console. Only run the full 50-case eval when a change is ready.

---

## MVP cut (~2 weeks) → full build (~4 weeks)

Get something interview-ready early, then deepen it.

- **MVP:** Phases 0–6 slimmed down, plus a 3-page site (Home, Agent replay, Evaluation) and short docs (one-page discovery, 3 ADRs, a 30/60/90).
- **Full:** everything below.

---

## Phase 0 — Scaffold (½ day)

**Prompt**
```
Read @PROJECT_BRIEF.md and @BUILD_PLAN.md. Do Phase 0 only.
Scaffold the repo exactly as in brief §8:
- uv workspace (root pyproject) with packages: data_gen, systems, ontology, mcp_server, agent, evals, exporter
- web/: Next.js App Router + TypeScript strict + Tailwind + shadcn/ui, static export configured
- Makefile with targets: world, systems, ontology, mcp, evals, export, web, all, test (placeholders for now)
- ruff + pytest configured; .env.example; .gitignore (data/*.db, data/*.pdf, traces/, .env, node_modules, .next, out)
- docs/engagement/decision-log.md with a header row
No features yet. Show me the tree when done.
```

**Done when:** `make test` runs and `cd web && pnpm dev` shows a placeholder page. Commit and tag `phase-0`.

---

## Phase 1 — Synthetic world (2–3 days)

**Prompt 1a — the people and the systems**
```
Phase 1a. Implement data_gen per brief §3.1–3.3 and §4.
Approach: generate a ground-truth Person population first (true_person_id), then derive each
system's records from it, then apply messiness transforms as separate functions whose rates live
in data_gen/config.yaml. Plant the dispute causes from §4 into billing data and write matching
tickets (plus noise tickets). Write data/ground_truth.json. Everything seeded and deterministic.
Propose the plan first and wait for my OK.
Tests: same seed → byte-identical DBs; each cause code present in configured proportions;
every dispute ticket has a label; messiness rates within ±2% of config.
Run tests and fix until green.
```

**Prompt 1b — policies**
```
Phase 1b. Draft the 8 policies from brief §3.4 as markdown in data_gen/policies_src/
(fictional, plain English, numbered sections, a version and effective date on each).
Make them consistent with the §4 resolution rules, e.g. the goodwill credit limits, and say
explicitly that any hardship signal must go to the hardship team.
Add a superseded v2023 Goodwill Credits policy with different limits.
Then render all of them to PDF with fpdf2 into data/policies/. Add `make world`.
```

**Your job:** edit the policy text yourself so it reads like a real retailer's. Then open the DBs (DB Browser for SQLite, or a notebook) and follow 10 people across all three systems. If it doesn't feel messy enough, raise the rates.

**Done when:** `make world` builds 3 DBs, about 9 PDFs and `ground_truth.json`, tests are green, and you can explain the mess in 60 seconds.

---

## Phase 2 — Source system APIs (1–2 days)

**Prompt**
```
Phase 2. Implement systems/ per brief §5.2: three FastAPI apps (crm :8001, billing :8002,
tickets :8003) reading the Phase 1 DBs, each with its own conventions (camelCase + offset
pagination; SAP-style uppercase fields + cursor pagination + YYYYMMDD dates; Zendesk-style
nested objects). Billing write endpoints for adjustments and rebills that require an internal
service token. Tickets write endpoints for comments and status. OpenAPI docs on each.
Contract tests with TestClient. `make systems` starts all three.
Run tests and fix until green.
```

**Done when:** all three `/docs` pages load and the tests are green. Commit.

---

## Phase 3 — Ontology and entity resolution (3–4 days)

This is the "Palantir move". Slow down here and understand every line.

**Prompt**
```
Phase 3. Implement ontology/ per brief §5.3.
1) Ingestion clients that call the Phase 2 APIs (not the DBs) and land raw records in
   ontology.db staging tables, keeping source + source_id.
2) Normalisation: phone → E.164, names → given/family, addresses standardised.
3) Entity resolution: blocking → deterministic rules → rapidfuzz scoring → confidence.
   Thresholds in config. Every match stores its evidence. Mid-confidence pairs → review_queue.
4) Unified object + link tables per the object model.
5) customer_360(person_id) returning a typed pydantic model.
6) evaluate_er(): precision, recall, F1, review-queue size, and the 10 worst errors with evidence.
Before coding: propose the blocking keys, rules, features and thresholds, and explain the
precision/recall trade-off of each threshold. Wait for my OK.
Tests: normalisers (table-driven), and customer_360 for 3 known people from ground truth.
```

**Your job:** tune the thresholds yourself and note why in `decision-log.md`. That's the core of ADR-002.

**Done when:** ER metrics print, you can whiteboard the pipeline, and you have one Customer 360 output you're proud of.

---

## Phase 4 — MCP server with guardrails (2–3 days)

**Prompt**
```
Phase 4. Implement mcp_server/ per brief §5.4 using the official MCP Python SDK.
- Read tools backed by ontology.db; write tools create ChangeRequests (pending) and NEVER call
  billing/tickets directly. approve_change / reject_change are supervisor-only and execute or
  discard via the Phase 2 write endpoints.
- Roles via API key (agent / supervisor / auditor). Auto-approve threshold in config, default 0.
- Audit table: every tool call with timestamp, role, tool, PII-masked args, result summary,
  change_request_id.
- search_policies: parse PDFs with pypdf, chunk by section, BM25 index, return passages with
  doc title, section, version; exclude superseded versions.
- Clear tool descriptions (they are the agent's documentation).
- stdio + streamable HTTP transports. `make mcp`.
Tests: agent role cannot approve; a write without approval changes nothing in billing;
one audit row per call; superseded policy never returned; PII masked in audit.
Then add .cursor/mcp.json so I can use this server from Cursor chat.
```

**Done when:** in Cursor chat you can say *"find the customer behind ticket 1042 and propose a fix"*, watch the tool calls happen and see a pending change request appear. Screen-record this; it's a great clip.

---

## Phase 5 — The agent and trace recorder (3–4 days)

**Prompt**
```
Phase 5. Implement agent/ per brief §5.5.
- Plain tool-use loop (no framework) acting as an MCP client to our server.
- Provider adapter (Anthropic / OpenAI) chosen by MODEL_PROVIDER env.
- System prompt in agent/prompts/v1.md encoding the workflow + hard rules from the brief.
- Max 15 tool calls, then escalate with reason LOOP_LIMIT.
- Trace recorder → traces/{run_id}.json: ticket, every model turn, tool call, truncated tool
  result, timings, tokens, estimated cost, final outcome, prompt version, model name.
- In batch mode, a deterministic "simulated supervisor" approves/rejects pending changes using
  the policy rules, so runs complete; record those decisions in the trace.
- CLI: `uv run python -m agent run --ticket 1042` and `--batch evals/cases.json`.
Propose the loop design and the v1 prompt first; wait for my OK.
```

**Your job:** write or heavily edit `v1.md` yourself. Run 5 hand-picked tickets (one per cause plus one hardship) and read every trace.

**Done when:** 5 tickets run end to end and the traces make sense to a human.

---

## Phase 6 — Evals (2–3 days)

Most portfolios skip this phase. It's where you stand out.

**Prompt**
```
Phase 6. Implement evals/ per brief §5.6.
- Select 50 cases from ground_truth.json, stratified as specified; save evals/cases.json.
- Deterministic scorers for each metric; LLM-judge only for reply quality using
  evals/rubrics/reply.md (store score + rationale).
- Classify every failure into the taxonomy.
- Output evals/results/{prompt_version}.json + a markdown summary.
- `make evals PROMPT=v1`.
Then run it and show me the top 3 failure categories with one example trace each.
```

**Your job (the best interview story you'll have):**
1. Pick the biggest failure category.
2. Fix it. The fix could be in the prompt (`v2.md`), the tool design or an ER threshold.
3. Re-run and compare v1 against v2.
4. Write half a page on what broke, why, what you changed and what it cost. That becomes an ADR and a page on the site.

**Done when:** v1 and v2 results exist with a clear delta, and hardship escalation recall is 100%.

---

## Phase 7 — Exporter and site (5–7 days)

**7a — Exporter**
```
Phase 7a. Implement exporter/ per brief §5.7 → web/public/data/*.json. Generate TypeScript
types in web/lib/types.ts that match the pydantic models. `make export`.
```

**7b — Shell + Home**
```
Phase 7b. Build the site shell per brief §6: layout, nav, persistent fictional banner, Home.
Design direction: calm consulting-report feel. Generous whitespace, serif headings, one accent
colour, data-dense but readable tables. No stock gradients or emoji. Mobile-first.
Every number comes from public/data JSON.
```

**7c — Data page**
```
Phase 7c. Data page: "The same customer in three systems" (raw records side by side with the
differences highlighted), the ER funnel (records → candidate pairs → auto-merged / review /
rejected), precision/recall, React Flow ontology graph for the 5 sample people, a Customer 360 card.
```

**7d — Agent replay (the centrepiece)**
```
Phase 7d. Agent page: ticket inbox → replay player for a recorded trace.
Play/pause/step, speed control, a vertical timeline of tool calls, an evidence panel,
policy-citation popovers, the change request + supervisor approval step, the final reply.
Label clearly: "Replay of a recorded run."
```

**7e — Evaluation page**
```
Phase 7e. Evaluation page: scoreboard, results by cause (Recharts), failure taxonomy,
drill-down into a failed v1 case and its v2 fix, v1 vs v2 comparison.
```

**7f — Engagement pages**
```
Phase 7f. Render docs/engagement/*.md for Discovery, Architecture (ADR index), Business case,
Rollout. Add the simplified Monte Carlo ROI widget on Business case (runs client-side).
```

**Done when:** the static export builds, every page works on your phone and no number is hard-coded.

---

## Phase 8 — Engagement documents (you write these; 2–3 days, start from Phase 3)

Put these in `docs/engagement/`:

- **`discovery.md`**
  - 5 simulated interviews: sponsor (Head of Customer Ops), billing ops lead, frontline agent, compliance manager, SAP platform owner.
  - For each: pains, quotes, constraints.
  - Where the 9 days actually go.
- **`stakeholders.md`**
  - Power/interest grid.
  - RACI for the deployment.
- **`process.md`**
  - Current-state and future-state swimlanes.
- **`adrs/`**
  - **ADR-001** Separate source DBs and APIs to mirror real silos
  - **ADR-002** Rules + fuzzy entity resolution with a human review queue (vs an ML matcher)
  - **ADR-003** MCP as the integration layer (vs direct function calls)
  - **ADR-004** Every write needs approval; auto-approve threshold as a later rollout lever
  - **ADR-005** Hardship signals always escalate
  - **ADR-006** BM25 policy retrieval with versioning (vs embeddings)
  - **ADR-007** Record and replay for the public demo
  - **ADR-008** The v1 → v2 fix from Phase 6
- **`rollout.md`**
  - **Day 30 — shadow mode:** the agent proposes, humans resolve, and the two are compared.
  - **Day 60 — assisted:** a human approves every action, for 3 proven causes.
  - **Day 90 — expand:** auto-approve credits ≤ $50 on proven causes, add more causes, monitoring live.
  - Also: training plan, comms, kill switch, success metrics.
- **`raid.md`**
  - Risks: wrong credit, missed hardship, PII exposure, drift, an SAP change freeze, frontline trust.
  - Assumptions, issues and dependencies.
- **`business-case.md`**
  - Assumptions table, cost model, link to the Monte Carlo widget.

**Cursor's role here:**
> "Act as a sceptical CFO / compliance manager / SAP platform owner. Attack this document. What would you refuse to sign off and why?"

---

## Phase 9 — Polish and ship (1–2 days)

- **README:** one architecture image, what's simulated, how to run it, what would change with a real client.
- **90-second video:** problem → the mess → agent replay → evals → business case.
- **Deploy** to Netlify. Add it to Ben's Terminal, your CV links and LinkedIn Featured.
- **Rehearse a 10-minute walkthrough** and prepare answers for these:
  - Why MCP rather than direct function calls?
  - What changes with a real SAP system and real data?
  - What happens when the agent is wrong? Who's accountable?
  - How did you choose the ER thresholds? What did each 0.05 cost?
  - How would you measure success in production, week by week?
  - What would you do in your first week at the real client?
  - How would this pass a security review (SOC 2, PII, audit)?
