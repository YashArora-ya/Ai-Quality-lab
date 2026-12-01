# AI QualityLab interview guide

Use this guide to explain the project from the code that actually exists. Do not memorize it word for word; follow a single question through the system.

## A 60-second explanation

“AI QualityLab is a local-first FastAPI project that demonstrates how to test grounded answers without pretending deterministic code is an AI model. It retrieves sections from two fictional appliance manuals, returns source IDs with every answer, and defaults to a clearly labelled no-LLM mode. A versioned six-case dataset checks required facts, forbidden claims, citations, and abstention. Each executed run is stored in SQLite with per-check evidence. A real OpenAI adapter is available only by explicit selection and is excluded from automated tests, so paid evaluation and deterministic regression checks remain distinct.”

## Walk through one request

1. The browser sends a question and `mode: demo` to `POST /api/ask` in `qualitylab/app.py`.
2. `AnswerService` asks `ManualStore` for the best sections.
3. `ManualStore` tokenizes the question, limits an explicitly named product, and ranks section overlap.
4. `DeterministicProvider` returns the highest-ranked manual text. It is labelled “no LLM used.”
5. The API returns the answer plus source IDs, titles, sections, and retrieval scores.
6. The browser escapes returned text before rendering it and shows citations separately.

## Walk through an evaluation

`EvaluationRunner` loads `datasets/v1/cases.json`. For every case it calls the same answer path users call, then `evaluate_case` records four checks:

- every required term is present;
- no forbidden term is present;
- every expected source ID was retrieved;
- abstention matches the case expectation.

The run total is calculated from those check objects, then `RunHistory` writes the complete case details to SQLite. The UI has no hard-coded score; before a run it says that no evaluation has run.

## Design choices and trade-offs

**Why lexical retrieval?** It is inspectable and sufficient for two manuals. It will miss synonyms and paraphrases at scale. A production extension could add embeddings while retaining source IDs and the same evaluation contract.

**Why return the whole section in demo mode?** It makes grounding obvious and deterministic. A production answer would usually synthesize a shorter response, which adds model variability and needs stronger faithfulness checks.

**Why SQLite?** It is zero-configuration, transactional, and easy for a local teaching project. Concurrent distributed workers would justify PostgreSQL and migrations.

**Why not use an LLM judge?** Exact rules are free, repeatable, and explainable. They are intentionally narrow: presence of a phrase does not prove semantic correctness. Human review or a separately labelled model judge could complement them, but should never be presented as the same signal.

**What prevents accidental cost?** Demo is the default; the real adapter is lazily imported; it requires both the optional dependency and `OPENAI_API_KEY`; the UI warns about cost; the batch LLM evaluation is API-only; and CI contains no key.

**How is hallucination handled?** Retrieval limits the available evidence, the real-model instruction says to use only excerpts, an unknown explicit demo product returns no results, and the answer path abstains. These controls reduce risk; they do not prove that every future model response is faithful.

## Questions you may be asked

**“Is 6/6 a model-quality claim?”** No. It is a measured regression result for this small, fictional dataset and the selected provider at one run. The database stores when, how, and against which dataset version the checks ran.

**“How would you add a third product?”** Add a fictional Markdown manual with a `Product ID`, then add versioned cases for its main facts, safety behavior, and at least one abstention or boundary case. The loader discovers Markdown files automatically.

**“What would you build next?”** Dataset schema validation, retrieval metrics such as recall at k, authenticated run access, database migrations, model response latency/token metadata, and human-reviewed adversarial cases. I would add them only after defining the decision each metric supports.

**“How do tests avoid contaminating history?”** Evaluation and API tests inject a `RunHistory` or application database under pytest's temporary directory. The Playwright fixture sets `QUALITYLAB_DB` to another temporary file.

**“What stayed from the starter project?”** `knowledge.py` and `test_knowledge.py` are unchanged. Their `demo_fan` and `demo_mixer` warranty values also match the fictional manuals.

## Live demonstration checklist

1. Start the server and point out the deterministic label before asking anything.
2. Ask for the fan warranty and open the returned `demo_fan#warranty` citation.
3. Ask about `demo_toaster` and show the abstention with no borrowed citation.
4. Run deterministic checks and explain that the score appeared only after execution.
5. Refresh and show SQLite-backed run history.
6. Open `/docs` to demonstrate the API contract.
7. Run pytest and distinguish unit/API checks from the opt-in Playwright test.

