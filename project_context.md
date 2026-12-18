# PROJECT_CONTEXT.md — Shaadi Seating Solver (Winter Hacks 2026)

## 1. Hackathon Context & Hard Constraints
- **Event:** WeMakeDevs × AWS Winter Hacks (Bharat Builds Tour — Event 03)
- **Theme:** Winter and the festive season
- **Problem Statement:** **Shaadi Seating Solver** — Seat 400 guests at an Indian winter wedding. Keep grandparents away from cold draughts, leave space for wheelchairs, separate feuding relatives, and dynamically rebalance the plan when a family RSVPs at the last minute.
- **Deadline:** Sunday, December 20, 2026, 11:59 PM IST (~48 hours remaining).
- **Mandatory AWS Rule:** Must visibly run on AWS cloud services and/or AWS open-source tools. Organizers explicitly suggested: **AWS Amplify, AWS Step Functions, AWS Lambda** (we are also adding **Amazon DynamoDB** and **AWS Strands Agents SDK**).
- **Judging Priorities:**
  1. **Working Execution:** One rock-solid, working end-to-end feature beats five half-built features.
  2. **Built on AWS:** Must be visibly demonstrable in a **under-3-minute recorded YouTube demo** (no live demo).
  3. **The "Hard Part":** Solving contested demand for warm/heated tables AND handling last-minute RSVPs with **minimal seat churn** (moving as few already-seated guests as possible).
  4. **Usability:** A judge who has never seen the app should understand the floorplan and controls in 5 seconds.
- **Explicit Out-of-Scope (DO NOT BUILD):** User login/authentication, WhatsApp/email invite bots, custom drag-and-drop room editor, payment systems, multi-event tenant management.

---

## 2. Product Vision & Core User Flow
**App Name (Working):** **Garma-Garam Seating** / **ShaadiSeat AI**

A single-screen, visual **Winter Wedding Command Center** preloaded with a realistic **400-guest Indian winter wedding dataset** across **40 tables (10 seats/table)** inside a North Indian winter banquet hall with distinct thermal and accessibility zones.

### Core User Journey (Mirrors the 3-Minute Demo)
1. **Inspect the Hall:** Judge opens the live AWS Amplify URL and sees a 2D interactive banquet floorplan of 40 tables color-coded by winter thermal zone (`HEATER_WARM`, `INDOOR_NEUTRAL`, `DOOR_DRAUGHT`), plus wheelchair-accessible aisles and stage proximity.
2. **Add Real-World Constraints in Natural Language:** User types or clicks a preset Hinglish/English wedding constraint into the AI Copilot (powered by **AWS Strands Agents SDK**), e.g.:
   - *"Keep Ramesh Uncle and Suresh Uncle at least 3 tables apart."*
   - *"Put Dadi and Nana near a heater with wheelchair access, and keep the bride's college friends near the DJ."*
   - The Strands Agent converts this into validated structured JSON constraints.
3. **Solve 400-Guest Seating (AWS Step Functions + Lambda):** Clicking **"Generate Optimal Seating"** triggers an AWS Step Functions workflow that validates constraints, runs a fast Python optimization solver on AWS Lambda, and saves the snapshot (`v1`) to DynamoDB. The floorplan populates with live metrics: **Hard Violations: 0**, **Thermal Comfort Score**, **Accessibility Score**, and **Solve Time (ms)**.
4. **The "Chaos Button" — Last-Minute RSVP Rebalancer (The Killer Feature):**
   - User clicks **"+8 Last-Minute Guests (Bua's Extended Family)"** (including 1 elderly wheelchair user + 1 feuding-relative constraint).
   - Step Functions runs the **Minimal-Churn Rebalancer** Lambda against snapshot `v1` in DynamoDB, producing snapshot `v2`.
   - The UI highlights **only the newly added guests (green)** and **the minimal set of relocated guests (amber)** with a clean **"Seat Churn Report"** (e.g., *"Seated 8 late VIPs while moving only 4 of 400 existing guests — 99% seating stability"*) and plain-English reasoning for every move.
5. **AWS Transparency Drawer:** A collapsible "AWS Execution Trace" panel shows the live Step Functions Execution ARN/status, Lambda duration, DynamoDB snapshot version (`v1 -> v2`), and Strands Agent tool-call JSON—making it easy to verify AWS integration during the demo video.

---

## 3. Target Architecture & Tech Stack

### Frontend
- **Framework:** React 18 + Vite + TypeScript + Tailwind CSS + Lucide Icons
- **Visualization:** Custom interactive SVG or CSS-Grid 2D Banquet Hall Floorplan (clean, crisp, zero heavy canvas bloat) with hover tooltips, zone heatmap toggle, table detail modal/drawer, and animated seat-diff arrows/highlights.
- **Hosting:** **AWS Amplify** (GitHub-connected CI/CD for a live public URL).

### Backend & AWS Cloud Layer
- **API Layer:** **Amazon API Gateway (HTTP API)** exposing REST endpoints to the React app (with CORS enabled).
- **Orchestration:** **AWS Step Functions** (Express or Standard Workflow) orchestrating 3 clean states:
  1. `ParseAndValidateConstraints` (Lambda)
  2. `SolveOrRebalanceSeating` (Lambda)
  3. `PersistSnapshotAndComputeDiff` (Lambda)
  - *Note:* Use a synchronous Express Workflow (`StartSyncExecution`) via API Gateway/Lambda trigger so the frontend gets the response immediately without polling complexity, while still logging a real execution graph in the AWS Step Functions Console.
- **Compute:** **AWS Lambda (Python 3.12)**.
  - **CRITICAL PACKAGING RULE:** Keep the solver in **pure Python standard library** (`math`, `random`, `copy`, `json`, `collections`) so Lambda deployment from Windows has zero Linux C-extension/wheel compatibility failures. Pure Python Simulated Annealing easily optimizes 400 guests in ~200–800 ms.
- **Database:** **Amazon DynamoDB** (`ShaadiSeatingTable`, Pay-Per-Request / Free Tier).
  - Stores wedding configuration, guest list, active constraints, and versioned seating snapshots (`PK = EVENT#<event_id>`, `SK = SNAPSHOT#<version>`).
- **AI Agent Layer:** **AWS Strands Agents SDK** (`strands-agents`) running as a natural-language constraint parser & explanation copilot.
  - Design the model provider behind a clean environment variable switch (`LLM_PROVIDER=bedrock|gemini|mock`) so it works natively with Amazon Bedrock if enabled, falls back to Gemini/free-tier API if Bedrock model access is pending, and has a deterministic rule-based parser fallback for demo reliability.
- **IaC / Deployment:** **AWS SAM (`template.yaml`)** so the entire backend (API Gateway, Step Functions, 3 Lambdas, DynamoDB) deploys in one command (`sam build && sam deploy --guided`), AND can also run locally via a lightweight **FastAPI local dev wrapper** for rapid frontend testing.

---

## 4. Data Models (Strict JSON Schemas)

### 4.1 Banquet Hall & Tables (`40 tables × 10 seats = 400 capacity` + buffer/overflow rules)
*Tip:* Configure **42 tables × 10 seats = 420 total seats** (starting with 400 guests = 95% occupancy) OR **40 tables × 10 seats** with 10 reserved buffer seats across tables so a +8 last-minute RSVP can genuinely trigger tight thermal-zone chain swaps without making the hall mathematically unsolvable. Using **41 tables (410 seats) for 400 initial guests** creates realistic high-pressure contention where warm tables are 100% full and late VIPs force smart cascading swaps.

```json
{
  "table_id": "T01",
  "label": "Table 1 (Heater A)",
  "row": 0,
  "col": 0,
  "capacity": 10,
  "thermal_zone": "HEATER_WARM",
  "wheelchair_slots": 2,
  "near_stage": true,
  "near_dj": false,
  "near_exit_draught": false
}
```
- `thermal_zone` enum: `"HEATER_WARM"` (12 tables), `"INDOOR_NEUTRAL"` (18 tables), `"DOOR_DRAUGHT"` (11 tables).

### 4.2 Guest Object
```json
{
  "guest_id": "G001",
  "name": "Kamla Devi (Dadi)",
  "family_group": "FAM_BRIDE_CORE",
  "side": "BRIDE",
  "age_group": "ELDERLY",
  "vip_tier": 1,
  "needs_wheelchair": true,
  "cold_sensitive": true,
  "prefers_quiet": true,
  "prefers_dj": false,
  "is_late_rsvp": false
}
```
- `age_group`: `"ELDERLY" | "ADULT" | "YOUNG_ADULT" | "CHILD"`
- `vip_tier`: `1` (Immediate family/Elders), `2` (Close relatives), `3` (Friends/Colleagues)

### 4.3 Constraint Object (Parsed by Strands Agent or Added via UI)
```json
{
  "constraint_id": "C01",
  "type": "SEPARATE_GUESTS",
  "severity": "HARD",
  "guest_ids": ["G014", "G029"],
  "min_table_distance": 3,
  "reason": "Ramesh Uncle and Suresh Uncle had a property dispute"
}
```
Supported `type` values:
- `SEPARATE_GUESTS` (Hard): Two guests/groups must be at different tables with Manhattan/Euclidean table distance >= `min_table_distance`.
- `KEEP_TOGETHER` (Hard/Soft): Guests (e.g., couple, parent+child, family_group) must share the same table.
- `REQUIRE_WHEELCHAIR` (Hard): Guest must be at a table with available `wheelchair_slots`.
- `REQUIRE_WARM_ZONE` (Soft/Hard): Elderly or cold-sensitive guests must avoid `DOOR_DRAUGHT` and strongly prefer `HEATER_WARM`.
- `PREFER_ZONE` (Soft): e.g., `near_stage` for immediate family, `near_dj` for college friends, `prefers_quiet` away from DJ.

### 4.4 Solver Output & Rebalance Diff Object
```json
{
  "snapshot_version": 2,
  "execution_arn": "arn:aws:states:ap-south-1:...",
  "solve_time_ms": 342,
  "metrics": {
    "total_guests": 408,
    "hard_violations": 0,
    "warm_zone_satisfaction_pct": 96.4,
    "family_cohesion_pct": 94.0,
    "overall_comfort_score": 95.8,
    "guests_moved_count": 4,
    "stability_pct": 99.0
  },
  "assignments": {
    "G001": "T01",
    "G002": "T01"
  },
  "table_summaries": [],
  "rebalance_diff": {
    "added_guests": [
      { "guest_id": "G401", "name": "Shanti Bua", "to_table": "T02", "reason": "Elderly + Wheelchair — assigned to heated accessible table" }
    ],
    "moved_guests": [
      { "guest_id": "G188", "name": "Rohan Verma", "from_table": "T02", "to_table": "T19", "reason": "Non-cold-sensitive young adult shifted to Indoor Neutral table to free warm wheelchair-accessible seat for Shanti Bua" }
    ]
  }
}
```

---

## 5. Core Algorithm Specification (The Technical Core)

Implement in `backend/solver/engine.py` using **pure Python** (zero native compilation dependencies).

### Objective / Penalty Function (Lower Energy = Better Seating)
Compute total penalty `E(assignment)`:
1. **Hard Constraints (Massive Penalty = `10,000` per violation):**
   - Table exceeds `capacity` (10).
   - Table wheelchair count exceeds `wheelchair_slots`.
   - Any `SEPARATE_GUESTS` pair seated at the same table or closer than `min_table_distance` (Euclidean distance on `(row, col)` grid).
   - `KEEP_TOGETHER` hard pairs split across tables (e.g., parents & young children).
   - `ELDERLY` or `cold_sensitive` guest placed in `DOOR_DRAUGHT` zone (`+5,000` penalty).
2. **Soft Constraints (Weighted Preferences):**
   - `ELDERLY` / `cold_sensitive` NOT in `HEATER_WARM`: `+120` (higher for `vip_tier == 1`).
   - `family_group` split across multiple tables: `+60` per extra split table.
   - `prefers_quiet` guest at `near_dj` table: `+80`.
   - `prefers_dj` guest far from DJ: `+25`.
   - `vip_tier == 1` far from stage: `+40`.
   - Mixing `BRIDE` and `GROOM` sides awkwardly when single-side tables are possible: `+10` (mild tie-breaker).
3. **Rebalance Churn Penalty (ONLY active in `mode == "rebalance"`):**
   - For every pre-existing guest whose assigned table differs from `previous_assignments[guest_id]`: add **`+350` churn penalty** (higher `+600` for VIP/Elderly so young/flexible guests get moved first!).
   - This mathematically guarantees the solver absorbs last-minute RSVPs into empty spots or displaces only the minimum number of low-friction guests (e.g., young adults/friends) to free heated wheelchair seats for late elderly VIPs.

### Optimization Strategy
- **Initial Solve (`mode="initial"`):**
  1. **Constraint-First Greedy Seeding:** Sort guests by constraint tightness (`needs_wheelchair` -> `ELDERLY` + `vip_tier` -> `SEPARATE_GUESTS` participants -> `family_group` size -> rest). Assign to the lowest-delta-penalty valid table.
  2. **Simulated Annealing / Steepest-Descent Local Search:** Run 3,000–6,000 fast delta-evaluated moves (single-guest relocate + two-guest swap) with exponential cooling (`T_start = 200`, `T_end = 1`). Track and return the best state seen.
  3. Target runtime: **< 1 second** for 400 guests in AWS Lambda (512 MB memory).
- **Minimal-Churn Rebalance (`mode="rebalance"`):**
  1. Lock `previous_assignments` as the starting state.
  2. Greedily insert the new late-RSVP guests into best candidate tables (even temporarily allowing a swap candidate in warm zones).
  3. Run a targeted Local Search / Simulated Annealing pass (2,000–4,000 iterations) with the **Churn Penalty enabled**, biasing move proposals toward tables touched by the new guests and their neighbors.
  4. Generate human-readable explanations for every moved and added guest in `rebalance_diff`.

---

## 6. Synthetic Dataset Generator (`backend/solver/seed_data.py`)
Create a deterministic (`random.seed(2026)`) generator producing **400 realistic Indian wedding guests** + **41 tables** (arranged in a clear 2D hall grid: Stage at top, Heater banks along left/top-inner walls, Main Entrance with Winter Draught at bottom, DJ corner at top-right):
- ~55 Elderly guests (`ELDERLY`, `cold_sensitive=True`), including ~14 wheelchair users.
- ~45 realistic Indian family groups (Sharma, Kulkarni, Malhotra, Deshmukh, Kapoor, Joshi, Verma, Nair, etc.) of sizes 2–8.
- **Pre-seeded "Wedding Drama" Constraints** (4–5 fun, relatable default constraints judges immediately recognize, e.g., *Ramesh Uncle vs. Suresh Uncle*, *Bride's Taiji must sit in Warm Zone*, *College gang near DJ*).
- **3 One-Click "Chaos Scenarios" for the Demo:**
  1. `+8 Late Guests: Bua's Extended Family` (includes 2 wheelchair elders + 1 feud constraint with an already-seated uncle).
  2. `Heater Malfunction: Table T03 & T04 Heaters Fail!` (dynamically flips two warm tables into `DOOR_DRAUGHT` and rebalances elderly guests with minimal churn!).
  3. `+6 Surprise VIPs: Groom's Boss & Family` (requires VIP Stage + Warm seats).

*(Note: The "Heater Malfunction" scenario is a massive winter-theme differentiator—include it if time permits!)*

---

## 7. API Endpoints Specification
Base URL configured via `VITE_API_BASE_URL` (switches seamlessly between `http://localhost:8000` and AWS API Gateway URL).

- `GET /api/health` — Returns status, AWS mode (`aws` vs `local`), DynamoDB connection status.
- `POST /api/event/init` — Seeds/resets the 400-guest winter wedding in DynamoDB (`v0`), returns tables, guests, default constraints.
- `POST /api/constraints/parse` — Takes `{ "text": "Keep Ramesh Uncle away from Suresh Uncle" }`, invokes **AWS Strands Agent**, returns structured `Constraint` JSON + agent reasoning trace.
- `POST /api/seating/solve` — Triggers **AWS Step Functions** (initial optimization), persists `v1` to DynamoDB, returns assignments + metrics + execution ARN.
- `POST /api/seating/rebalance` — Takes `{ "scenario": "late_rsvp_bua" | "heater_failure" | "custom", "new_guests": [...], "table_updates": [...], "new_constraints": [...] }`, triggers **AWS Step Functions** minimal-churn rebalancer against latest DynamoDB snapshot, persists `v(n+1)`, returns assignments + `rebalance_diff` + metrics.

---

## 8. Recommended Repository Structure
```text
shaadi-seating-solver/
├── PROJECT_CONTEXT.md          # This specification
├── README.md                   # Architecture diagram, setup, AWS proof, AI tools disclosure
├── template.yaml               # AWS SAM template (API GW + Step Functions + 3 Lambdas + DynamoDB)
├── backend/
│   ├── requirements.txt        # strands-agents, boto3, fastapi, uvicorn (local dev)
│   ├── local_server.py         # FastAPI wrapper mimicking API GW + Step Functions locally
│   ├── solver/
│   │   ├── __init__.py
│   │   ├── models.py           # Dataclasses / validation helpers
│   │   ├── seed_data.py        # Deterministic 400-guest Indian winter wedding generator
│   │   └── engine.py           # Pure-Python Simulated Annealing + Minimal-Churn Rebalancer
│   ├── agent/
│   │   ├── __init__.py
│   │   └── constraint_agent.py # AWS Strands Agents SDK natural-language parser & explainer
│   └── lambdas/
│       ├── parse_constraints.py
│       ├── solve_seating.py
│       ├── persist_diff.py
│       └── api_handler.py      # Triggers Step Functions StartSyncExecution & serves init/state
├── statemachine/
│   └── seating_workflow.asl.json  # AWS Step Functions Amazon States Language definition
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── tailwind.config.js
    └── src/
        ├── App.tsx
        ├── api/client.ts
        ├── types/seating.ts
        └── components/
            ├── HeaderMetrics.tsx      # Comfort score, Hard Violations, Churn Stability %
            ├── BanquetFloorplan.tsx   # Interactive 2D thermal floorplan (41 tables)
            ├── TableInspectorModal.tsx# Click any table to inspect guests, constraints & moves
            ├── StrandsCopilotPanel.tsx# Natural language constraint input + preset pills
            ├── ChaosControlBar.tsx    # +8 Late RSVP & Heater Failure demo triggers
            ├── ChurnDiffDrawer.tsx    # Before -> After relocated guests & reasoning
            └── AwsTracePanel.tsx      # Live Step Functions ARN, Lambda ms, DynamoDB snapshot
```

---

## 9. Phased Build Instructions for AI Assistant
Build strictly in this order. Verify each phase runs cleanly before starting the next:

- **Phase 1 — Core Solver & Seed Data (`backend/solver/`)**
  - Build `seed_data.py` (400 guests, 41 tables, thermal zones, default drama constraints) and `engine.py` (initial SA solver + minimal-churn rebalancer).
  - Write a quick CLI test script `backend/test_solver.py` verifying: 0 hard violations on 400 guests, < 1.5s runtime, and <= 8 moved guests when adding +8 late VIP guests.
- **Phase 2 — AWS Strands Agent & Local API (`backend/agent/` + `backend/local_server.py`)**
  - Build `constraint_agent.py` using `strands-agents` (`from strands import Agent, tool`) with custom tools (`lookup_guest_by_name`, `validate_constraint_schema`) and a clean deterministic fallback if no LLM key is set.
  - Expose all endpoints via `local_server.py` (FastAPI) with in-memory fallback when `USE_DYNAMODB=false`.
- **Phase 3 — Visual React Frontend (`frontend/`)**
  - Build a rich, warm-winter-themed UI (deep midnight slate + warm marigold/amber heater glow + icy frost blue draught zones).
  - Ensure all 41 tables fit cleanly on a desktop screen without awkward scrolling, with clear badges for wheelchair slots, heater glow, guest count (`10/10`), and green/amber highlight rings after a Chaos Rebalance.
- **Phase 4 — AWS Cloud Deployment (`template.yaml` + `statemachine/` + `backend/lambdas/`)**
  - Package Lambda handlers, Step Functions ASL definition (`seating_workflow.asl.json`), DynamoDB table, and HTTP API in `template.yaml` for AWS SAM deployment (`ap-south-1` Mumbai region).
  - Connect `frontend/.env.production` to the live API Gateway URL and deploy `frontend/` to **AWS Amplify**.
- **Phase 5 — Polish & Submission Assets**
  - Add a clean Mermaid architecture diagram to `README.md`, list AI coding tools used, and verify the full flow end-to-end for the <3-minute demo video.

---

## 10. Strict Engineering Rules for the AI Assistant
1. **No broken placeholders:** Every button shown in the UI must execute real backend logic.
2. **Pure Python in `solver/`:** Do NOT import `scipy`, `ortools`, `numpy`, or `pandas` inside `backend/solver/` so AWS Lambda ZIP deployment works immediately without architecture mismatches.
3. **Deterministic & Fast:** Keep solver iterations tuned so API responses return well within AWS API Gateway's timeout (target < 2 seconds end-to-end).
4. **Demo-First Visuals:** Make thermal zones (Heaters vs. Cold Draughts), wheelchair icons, and Before/After moved-guest highlights unmistakable even on a compressed 1080p YouTube recording.
5. **Clean Error Handling:** If DynamoDB or Bedrock/LLM credentials are missing locally, fail gracefully with clear console logs and fallback mode rather than crashing the UI.
