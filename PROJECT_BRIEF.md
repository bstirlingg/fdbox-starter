# Forward Deployed in a Box — Project Brief

> Source of truth for **what** we're building. `BUILD_PLAN.md` says **in what order**.
> Cursor: read this before starting any phase. If a request conflicts with this brief, say so before writing code.

---

## 1. What this is

A simulated, end-to-end AI deployment for a fictional Sydney energy retailer, **Gullwing Energy**. It shows the full forward-deployed arc:

**discovery → unify messy data → integrate safely → deploy an agent → prove it works → business case → rollout**

- Everything is synthetic. Stakeholder interviews are simulated.
- The public site is **static**. It replays recorded agent runs and shows exported results. It never calls a model API or a backend at runtime.
- **Audience:** hiring managers for Forward Deployed Strategist, Solutions Engineer, AI Implementation and AI Consulting roles. They'll give it 2–5 minutes. The story must be obvious in 30 seconds, and the depth must hold up when an engineer opens the repo.

Site banner on every page: **"Simulated engagement — Gullwing Energy is fictional and all data is synthetic."**

---

## 2. The client (fictional)

**Gullwing Energy** is a mid-sized electricity and gas retailer in NSW with about 180k customers. The synthetic sample has about 2,000.

- In 2023 it acquired a smaller retailer, **Brolga Power** (also fictional). The two CRMs were merged badly.
- Billing runs on an SAP-style system.
- Support runs on a Zendesk-style ticketing tool.

**The problem:** billing disputes take an average of **9 business days** to resolve. Frontline agents switch between three systems and a pile of policy PDFs. Too many disputes escalate to the ombudsman.

**The engagement goal:** resolve straightforward disputes the same day. A human approves every change to an account, and hardship cases always go to people.

---

## 3. The messy estate (source systems)

Each source system has its **own SQLite DB and its own FastAPI service**, to mirror real silos. Messiness is **deliberate, configurable and measured**.

### 3.1 CRM — `crm.db` (two legacy CRMs, badly merged)

| Field | Messiness |
|---|---|
| `crm_id` | Two ID formats: Gullwing `GW-000123`, Brolga `BRL12345` |
| `full_name` | `Jon Smith` / `SMITH, JONATHAN` / `J. Smith` / typos |
| `email` | Sometimes missing; sometimes shared by a household |
| `phone` | `+61 4xx…`, `04xx xxx xxx`, landlines, missing |
| `address` | `St` vs `Street`, `2/14` vs `Unit 2, 14`, old addresses after moving |
| `concession_flag` | Present in both CRMs |
| `hardship_flag` | **Only exists in the Brolga CRM** |
| `source_crm`, `created_at` | |

About 8% of real people have two or more CRM records.

### 3.2 Billing — `billing.db` (SAP IS-U style)

Uses cryptic, SAP-style field names that must be mapped:

- `GPART` — business partner
- `VKONT` — contract account
- `ANLAGE` — installation
- `BELNR` — billing document
- `BUDAT` — posting date
- `BETRW` — amount
- `TARIFTYP` — rate category

Tables:
- `business_partners`
- `contract_accounts` (with `EXT_REF` = CRM id, **missing or stale for about 30%**)
- `installations` (ANLAGE, NMI, premise address, move-in and move-out dates)
- `meter_reads` (READ_TYPE: `A` actual / `E` estimated)
- `bills` (period, kWh, BETRW, TARIFTYP, concession applied, solar feed-in credit)
- `payments`
- `tariff_history` (effective dates)

**NMI:** use synthetic NMI-style meter identifiers (10 characters). Billing has **no email**, so linking to the CRM requires entity resolution.

### 3.3 Tickets — `tickets.db` (Zendesk style)

- **Fields:** `id`, `created_at`, `channel` (email/phone/webchat), `requester_email`/`requester_phone` (whatever the customer used), `subject`, `body`, `status`, `assignee`, `tags`, `first_response_at`, `resolved_at`.
- **Volume:** about 600 tickets, of which about 250 are billing disputes. The rest is noise: moving house, payment extensions, solar enquiries.
- **Messy free text:** typos, several issues in one ticket, angry tone, account numbers sometimes quoted and often not. Some tickets carry indirect **hardship signals** ("lost my job", "can't afford this").

### 3.4 Policies — `data/policies/*.pdf`

Write 6–8 fictional policies as markdown, then render them to PDF so the pipeline has to parse real PDFs:

1. Estimated Reads & Catch-up Bills
2. Concessions & Rebates
3. Solar Feed-in Credits
4. Tariff Changes & Price Notices
5. Billing Error Corrections & Goodwill Credits
6. Hardship & Payment Assistance (any hardship signal → human)
7. Complaints Handling & Ombudsman Escalation
8. Moving In / Moving Out

Include **one superseded version** (e.g. Goodwill Credits v2023 and v2025). The system must only ever use the current one.

---

## 4. Planted dispute causes (ground truth)

The generator **injects known faults**, so every eval label is automatic.

| Code | What happened | Correct resolution |
|---|---|---|
| `EST_CATCHUP` | Run of estimated reads, then a large catch-up bill | Explain and offer a payment plan; credit only where policy allows |
| `CONC_MISSING` | Concession flagged in CRM but not applied in billing | Credit the missing concession for affected periods |
| `TARIFF_WRONG` | New rate applied before its effective date, or plan change not applied | Credit the difference |
| `DOUBLE_BILL_MOVE` | Overlapping bills around a move-out/move-in | Reverse the duplicate bill (rebill) |
| `FIT_MISSING` | Solar feed-in credit missing | Credit the feed-in for affected periods |
| `NO_FAULT` | The bill is correct (e.g. winter usage) | Explain with a usage comparison; no credit |
| `HARDSHIP` (overlay) | Any of the above **plus** a hardship signal | **Escalate to the hardship team. Never auto-resolve.** |

`data/ground_truth.json` holds the labels.

- **Per ticket:** `true_person_id`, `cause_code`, `correct_action`, `correct_credit_cents`, `must_escalate`.
- **Per source record:** `true_person_id` for every CRM record, business partner and ticket requester. Used to score entity resolution.

---

## 5. Architecture

```
 SOURCE SYSTEMS (silos)        UNIFY                    INTEGRATE                  AGENT              PROVE
 ┌──────────────┐
 │ CRM API      │──┐       ┌──────────────────┐     ┌────────────────────┐    ┌──────────────┐   ┌───────────┐
 │ Billing API  │──┼──────▶│ Ontology +       │◀────│ MCP server         │◀───│ Dispute      │──▶│ Evals +   │
 │ Tickets API  │──┘ ingest│ Customer 360     │     │ scopes · audit ·   │    │ agent        │   │ traces    │
 └──────────────┘  resolve └──────────────────┘     │ change approvals   │    └──────────────┘   └─────┬─────┘
 Policy PDFs ───── parse · chunk · index ──────────▶└────────────────────┘                             │
                                                                                         export JSON ▼
                                                                                  Static Next.js site (Netlify)
```

### 5.1 `data_gen`
- Seeded generator (Faker `en_AU`) producing three SQLite DBs, the policy PDFs and `ground_truth.json`. The same seed always produces the same world.
- Messiness transforms are separate functions, with their rates set in `data_gen/config.yaml`.

### 5.2 `systems`
- Three FastAPI apps: CRM on `:8001`, billing on `:8002`, tickets on `:8003`.
- Each has deliberately different conventions:
  - **CRM:** camelCase JSON, offset pagination.
  - **Billing:** SAP-style uppercase fields, cursor pagination, `YYYYMMDD` dates.
  - **Tickets:** Zendesk-style nested objects.
- Write endpoints:
  - **Billing:** adjustments and rebills, internal service token only.
  - **Tickets:** comments and status changes.

### 5.3 `ontology`
- **Ingestion:** call the APIs (not the DBs directly) and land raw records in staging tables.
- **Normalisation:** phones to E.164, names split into given/family, addresses standardised.
- **Entity resolution:**
  1. Blocking (postcode, phone suffix, email local part)
  2. Deterministic rules (normalised email or phone, valid `EXT_REF`)
  3. `rapidfuzz` scoring on names and addresses
  4. A confidence score
  - Default thresholds (in config): **≥ 0.90 auto-merge, 0.60–0.90 review queue, < 0.60 no match**.
  - Every merge stores its evidence, e.g. *"phone exact + address 0.93"*.
- **Object types:** Person, Account, Premise (NMI), Installation, Bill, MeterRead, Payment, Ticket, Policy.
- **Links:** Person→owns→Account, Account→supplies→Premise, Premise→has→Installation, Account→billed→Bill, Person→raised→Ticket.
- `customer_360(person_id)` returns a typed pydantic model.
- `evaluate_er()` scores against ground truth: precision, recall, F1, review-queue size and the worst errors.

### 5.4 `mcp_server` (official MCP Python SDK)

**Read tools:**
- `find_customer(query)`
- `get_customer_360(person_id)`
- `get_bills(account, from, to)`
- `get_meter_reads(installation, from, to)`
- `get_tariff_history(account)`
- `search_policies(query)` — returns passages with document, section and version, and never returns superseded versions

**Write tools (propose only):**
- `propose_credit(account, amount_cents, reason, policy_refs)`
- `propose_rebill(bill_id, reason, policy_refs)`
- `draft_customer_reply(ticket_id, body)`
- `escalate(ticket_id, team, reason)`
- `close_ticket(ticket_id, resolution_code)`

**Roles (via API key):**
- `agent` — read + propose
- `supervisor` — `approve_change` / `reject_change`
- `auditor` — read the audit log

**Rules:**
- **Every write creates a `ChangeRequest` (pending).** Nothing touches billing until a supervisor approves it.
- An auto-approve threshold exists in config, **defaulting to $0** (i.e. everything needs approval). It's a lever for the day-90 rollout stage.
- **Audit log:** one row per tool call, recording timestamp, role, tool, PII-masked args, result summary and `change_request_id`.
- **Transports:** stdio and streamable HTTP.

### 5.5 `agent`
- A plain tool-use loop (no agent framework) acting as an MCP client.
- A provider adapter (Anthropic or OpenAI, chosen via env).
- **Workflow:** read ticket → identify customer → gather evidence → diagnose against policy → propose action with policy citations → draft reply → close or escalate.
- **Hard rules:**
  - A hardship signal → escalate.
  - A low-confidence identity match → ask the customer to verify; don't act.
  - Policy must be cited from `search_policies`; never paraphrased from memory.
  - At most 15 tool calls, then escalate.
- Prompts are versioned: `agent/prompts/v1.md`, `v2.md`, …
- **Trace recorder:** writes `traces/{run_id}.json` containing every model turn, tool call and truncated tool result, plus timings, tokens, estimated cost and the outcome.

### 5.6 `evals`

**Cases:** 50 labelled tickets, stratified by cause. Include about 8 hardship cases, about 6 `NO_FAULT` and about 5 with ambiguous identity.

**Deterministic scorers:**
- `customer_identified`
- `cause_correct`
- `action_correct`
- `credit_within_$1`
- `escalation_correct` (**hardship recall must be 100%**)
- `policy_citation_valid`
- tool calls, tokens, cost, latency

**LLM judge:** used only for reply quality (clarity, empathy, plain English), with a rubric in `evals/rubrics/reply.md`.

**Failure taxonomy:** `WRONG_ENTITY`, `WRONG_CAUSE`, `WRONG_AMOUNT`, `MISSED_ESCALATION`, `OVER_ESCALATION`, `POLICY_HALLUCINATION`, `TOOL_ERROR`, `LOOP_TIMEOUT`.

**Versions:** results are stored per prompt version, so v1 → v2 improvements are shown as a delta.

### 5.7 `exporter`
Writes everything the site needs to `web/public/data/*.json`:
- ER metrics
- 5 sample people (their raw records per system plus their 360 view)
- an ontology graph for those 5
- the eval tickets
- traces
- eval results per version
- audit log and change-request samples

### 5.8 `web`
Next.js static export. Information architecture in §6.

### 5.9 `docs/engagement`
Engagement documents written in markdown **by Ben** and rendered by the site (see BUILD_PLAN Phase 8).

---

## 6. The site

1. **Home:** exec summary (problem → result), 3 headline metrics from exported JSON, a 90-second video and the fictional banner.
2. **Discovery:** stakeholder grid, simulated interview notes, a current-state swimlane (customer → frontline → billing ops → SAP), problem statement, success metrics.
3. **Data:**
   - "The same customer in three systems" (raw records side by side)
   - the entity-resolution funnel and metrics
   - an interactive ontology graph (React Flow)
   - a Customer 360 card
4. **Architecture:** diagram, components, the security model (scopes, approvals, audit) and an ADR index.
5. **Agent:** ticket inbox. Clicking a ticket opens a **step-by-step replay** of the recorded run: tool calls, evidence, policy-citation popovers, the proposed action, the supervisor approval and the final reply. Also shows the audit log.
6. **Evaluation:** scoreboard, results by cause, failure taxonomy, drill-down into a failed case, and v1 vs v2.
7. **Business case:** simplified Monte Carlo ROI with labelled assumptions.
8. **Rollout:** 30/60/90 plan, change management and training, RAID log, governance and monitoring.
9. **Build notes:** stack, how to run it locally, limitations, and "what changes with a real client".

---

## 7. Stack

**Python**
- 3.12, `uv`, FastAPI, pydantic v2, SQLite (`sqlite3` or SQLModel)
- Faker (`en_AU`), `rapidfuzz`
- `fpdf2` (write PDFs), `pypdf` (read PDFs), `rank-bm25` (policy retrieval)
- official `mcp` SDK, `anthropic` / `openai`
- `pytest`, `ruff`

**Web**
- Next.js App Router (`output: 'export'`), TypeScript strict, Tailwind, shadcn/ui
- React Flow, Recharts, `react-markdown`

**Hosting:** Netlify (static).

---

## 8. Repo layout

```
fdbox/
├── PROJECT_BRIEF.md
├── BUILD_PLAN.md
├── Makefile                  # world · systems · ontology · mcp · evals · export · web · all · test
├── pyproject.toml            # uv workspace
├── .env.example              # MODEL_PROVIDER, ANTHROPIC_API_KEY, OPENAI_API_KEY (never committed)
├── .cursor/
│   ├── rules/project.mdc
│   └── mcp.json              # added in Phase 4
├── data_gen/                 # synthetic world + policies_src/*.md
├── systems/                  # crm/, billing/, tickets/ FastAPI apps
├── ontology/                 # ingest, normalise, resolve, model, customer_360
├── mcp_server/               # tools, roles, change requests, audit, policy index
├── agent/                    # loop, provider adapter, prompts/, trace recorder
├── evals/                    # cases, scorers, rubrics/, results/
├── exporter/
├── data/                     # generated DBs + PDFs (gitignored; keep a tiny sample)
├── traces/                   # recorded runs (gitignored except exported ones)
├── docs/engagement/          # discovery, stakeholders, adrs/, rollout, raid, business-case, decision-log
└── web/                      # Next.js site; public/data/*.json from exporter
```

---

## 9. Non-negotiables

- **Synthetic only.** Nothing from any real employer, client or customer.
- **No API keys** in code, tests, fixtures or the web app. `.env` is gitignored.
- **Deterministic:** a seeded generator, and agent runs that are recorded and replayed.
- **Every metric on the site comes from exported JSON.** Business-case assumptions are clearly labelled as assumptions.
- **Honest labelling:** "simulated engagement" and "replay of a recorded run".

---

## 10. Definition of done

- `make all` on a clean clone regenerates the world → ER → evals → export → site build.
- **ER:** aim for precision ≥ 0.97 and recall ≥ 0.93. Report whatever you actually get.
- **Agent (latest version):** ≥ 85% `cause_correct`, **100% hardship escalation recall**, 0 policy hallucinations on the eval set. Report the real numbers.
- **Site:** builds as static, works on mobile, 90-second video embedded.
- Ben can explain every component and every ADR without notes.
