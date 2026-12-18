# ShaadiSeat AI · Winter Wedding Command Center

**Winter Hacks 2026** · [2 minute 40 second demo script](DEMO_SCRIPT.md)

At a North Indian winter wedding, 400 guests share 41 tables. Only 12 tables have heaters. Some guests need wheelchair space, grandparents need protection from the entrance draught, and two uncles have to stay three tables apart. ShaadiSeat AI turns those requests into a seating plan that a planner can inspect table by table.

## The hard part

Ten spare seats sound generous until Shanti Bua arrives with seven relatives, including two wheelchair users in the party. An empty chair by the entrance cannot meet every guest’s needs. And once dinner starts, every table change means finding someone in a crowded hall.

The pure-Python solver seats family groups together where possible, prioritizes accessibility and warmth, then improves the plan with simulated annealing and targeted swaps. A split costs 180 points per extra table. During rebalance, moving an existing guest costs 350 points, or 600 for an elder or tier-one VIP. Capacity, wheelchair limits, mandatory separation and protection from draughts remain hard constraints.

The planner sees new arrivals in green and relocations in amber. The seat churn report explains each change. Two other scenarios simulate failed heaters at T03 and T04 and a surprise visit from the groom’s boss and family.

## Benchmarks

One local run of `python backend/test_solver.py` on Python 3.10 with seed 2026. Each scenario starts from the same 400-guest plan. Times cover the solver only and vary by machine.

| Scenario | Seated | Hard violations | Time | Warm-zone satisfaction | Whole-family cohesion | Existing guests moved | Stability |
|---|---:|---:|---:|---:|---:|---:|---:|
| Initial plan | 400 | 0 | 102 ms | 100% | 100% | 0 | — |
| Bua’s family +8 | 408 | 0 | 103 ms | 98.25% | 97.83% | 2 | **99.50%** |
| Heater failure | 400 | 0 | 328 ms | 100% | 91.11% | 20 | 95.00% |
| Boss’s family +6 | 406 | 0 | 123 ms | 100% | 95.65% | 6 | 98.50% |

Warm-zone satisfaction counts guests needing warmth who received heated seats. Cohesion counts multi-person families seated entirely together. Stability measures the share of existing guests who kept their table. For Bua’s arrival, that was **398 of 400**.

## AWS architecture

```mermaid
flowchart TD
    UI["AWS Amplify · React floorplan"] --> GW["Amazon API Gateway · HTTP API"]
    GW --> API["API Lambda"]
    API -->|Parse request| Tools["AWS Strands Agents SDK · guest lookup and validation"]
    API -->|StartSyncExecution| SF
    subgraph SF["AWS Step Functions · Express"]
        A["Lambda · ParseAndValidateConstraints"] --> B["Lambda · SolveOrRebalanceSeating"]
        B --> C["Lambda · PersistSnapshotAndComputeDiff"]
    end
    API -->|Initialize and read| DB[("Amazon DynamoDB · ShaadiSeatingTable")]
    DB -->|Current snapshot| A
    C -->|Atomic snapshot and head update| DB
    SF -. Execution logs .-> CW["Amazon CloudWatch"]
```

The API Lambda handles requests and returns the synchronous workflow result. The three workflow Lambdas validate the event, compute assignments and differences, then publish the snapshot. DynamoDB stores each wedding under `EVENT#<event_id>` with sort keys `SNAPSHOT#0`, `SNAPSHOT#1`, and so on. A conditional transaction prevents a stale solve from replacing a newer plan.

The SAM template and local server default to deterministic English/Hinglish parsing through Strands-decorated tools. The trace reports the actual mode. The local agent also supports `LLM_PROVIDER=bedrock` or `gemini` with the corresponding AWS credentials or `GEMINI_API_KEY`.

## Run locally

Use Python 3.10–3.12 and Node.js 22 with npm. Start both terminals at the repository root.

**1. Prepare the backend.** Create a virtual environment with `python -m venv .venv`. Activate it with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash.

```sh
python -m pip install -r backend/requirements.txt
python backend/test_solver.py
python backend/test_api.py
python -m uvicorn local_server:app --app-dir backend --port 8000
```

The default local API uses in-memory snapshots and runs without cloud credentials. Check [API health](http://localhost:8000/api/health).

**2. Start the frontend** in the second terminal.

```sh
cd frontend
npm ci
npm run dev
```

**3. Open [ShaadiSeat AI](http://localhost:5173).** Ask “Dadi ko heater ke paas bithao”, submit the request, then select **Generate Optimal Seating**. Click **+8 Late Guests: Bua's Family** to inspect the changes. Use **Reset Wedding** before trying another scenario from the original plan.

## Deploy to AWS

Install the AWS SAM CLI and configure AWS credentials with stack deployment permissions. Use Python 3.12 in a Linux build environment for Lambda-compatible dependencies. From the repository root in Bash or PowerShell 7, run

```sh
sam build && sam deploy --guided
```

Choose a stack name, confirm Mumbai (`ap-south-1`), and allow SAM to create the IAM roles. The stack outputs `ApiEndpoint` and `StateMachineArn`. Verify the endpoint by opening its URL with `/api/health` appended.

In AWS Amplify Hosting, connect the repository’s `main` branch, select `frontend` as the monorepo app root, and use [the Amplify build settings](frontend/amplify.yml). Set `VITE_API_BASE_URL` to the stack’s `ApiEndpoint` without an `/api` suffix before building. Deploy and check **AWS Trace** after solving.

The demo uses one shared active wedding. Opening the app initializes a fresh wedding, so keep the same browser tab open through the recording.

## AI Coding Tools Used

OpenAI Codex assisted with solver design and implementation, synthetic wedding data, the Strands and FastAPI integration, React UI, AWS infrastructure, tests, documentation and demo preparation.
