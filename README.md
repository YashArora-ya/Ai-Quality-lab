# AI QualityLab

AI QualityLab is a compact teaching project for testing grounded AI-style answers. It searches two **fictional** appliance manuals, returns cited text, evaluates answers with visible rules, and stores actual evaluation runs in SQLite.

The default path is **deterministic demo mode (no LLM used)**. A real OpenAI model is optional, explicitly selected, and may incur provider charges. The test suite and CI never make paid model calls.

The original `knowledge.py` warranty function and `test_knowledge.py` tests are preserved unchanged.

## Quick start on Windows PowerShell

From this folder (`D:\ai-qualitylab`), reuse the existing Python 3.12 virtual environment:

```powershell
cd D:\ai-qualitylab
.\ai-qualitylab\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn qualitylab.app:app --reload
```

Open <http://127.0.0.1:8000>. Stop the server with `Ctrl+C`.

If PowerShell blocks activation, either run the environment's Python directly:

```powershell
.\ai-qualitylab\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\ai-qualitylab\.venv\Scripts\python.exe -m uvicorn qualitylab.app:app --reload
```

Or create a conventional root environment:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The API documentation is at <http://127.0.0.1:8000/docs>.

## Verify the project

Run the warranty, retrieval, evaluation, and API tests:

```powershell
python -m pytest -m "not e2e" -q
```

Run the browser test after installing Chromium once:

```powershell
python -m playwright install chromium
$env:RUN_E2E = "1"
python -m pytest tests\e2e -q
Remove-Item Env:RUN_E2E
```

The browser test starts its own temporary server and database. It asks a question, verifies the deterministic label and citation-backed answer, runs the real rule checks, and verifies the displayed measured total.

## What the evaluation means

The versioned dataset is [`datasets/v1/cases.json`](datasets/v1/cases.json). Each case declares required terms, forbidden terms, expected source IDs, and expected abstention behavior. [`qualitylab/evaluation.py`](qualitylab/evaluation.py) executes those rules and records every result and its evidence. It does not use an LLM as a hidden judge.

The UI begins with “No evaluation has been run.” A score appears only after the API actually executes the cases. Run history is stored in `data/qualitylab.db`, which is deliberately ignored by Git. Set a different location when needed:

```powershell
$env:QUALITYLAB_DB = "D:\temp\my-qualitylab-runs.db"
python -m uvicorn qualitylab.app:app
```

Example API calls while the server is running:

```powershell
$body = @{ question = "How long is the demo_fan warranty?"; mode = "demo" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/ask -ContentType application/json -Body $body

$evaluation = @{ mode = "demo" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/evaluations -ContentType application/json -Body $evaluation
```

## Optional real LLM mode

This is not required for the project or its tests. If you intentionally want to make real, potentially paid calls:

```powershell
python -m pip install -r requirements-llm.txt
$env:OPENAI_API_KEY = "your-key-here"
$env:OPENAI_MODEL = "gpt-5-mini"  # optional override
python -m uvicorn qualitylab.app:app --reload
```

Choose “Real LLM” in the answer-mode list, or send `"mode": "llm"` to the API. If the key or optional package is missing, the API returns a clear error; it never silently falls back and labels the result as real. LLM evaluation is available through `POST /api/evaluations` with `mode: llm`, but it is deliberately absent from the UI button to prevent accidental batch charges.

## Architecture

```text
Browser UI / API client
          |
          v
 FastAPI (qualitylab/app.py)
      |                  |
      v                  v
AnswerService      EvaluationRunner ----> SQLite RunHistory
      |                  |
      v                  v
 ManualStore       datasets/v1/cases.json
      |
      v
fictional Markdown manuals
```

- `qualitylab/retrieval.py` splits manual Markdown by section and ranks chunks using readable token overlap. An explicit unknown `demo_*` product produces no cross-product guess.
- `qualitylab/answering.py` owns the provider boundary. `DeterministicProvider` returns the best retrieved section; `OpenAIProvider` is constructed only for explicit `llm` requests.
- `qualitylab/evaluation.py` loads the versioned cases, applies four deterministic checks per case, and writes run metadata plus full case evidence to SQLite.
- `qualitylab/app.py` is an application factory, which lets tests use a temporary database. It also serves the static HTML, CSS, and JavaScript.
- `tests/` covers the preserved warranty behavior, retrieval, opt-in model boundary, rules, persistence, API, and one Playwright user journey.
- `.github/workflows/ci.yml` runs free deterministic tests first, then the Playwright browser test. It has no model key and performs no paid evaluation.

This deliberately avoids a vector database, frontend framework, ORM, and background queue. Those can be useful at larger scale, but here they would hide the quality concepts a beginner should be able to trace end to end.

## Adding a test case

1. Add a case with a unique ID to `datasets/v1/cases.json`.
2. State only evidence that exists in the fictional manuals.
3. Run `python -m pytest -m "not e2e" -q`.
4. When changing the dataset contract materially, create `datasets/v2/` instead of silently changing the meaning of v1.

For an explanation you can use in a project review, see [`INTERVIEW_GUIDE.md`](INTERVIEW_GUIDE.md).

