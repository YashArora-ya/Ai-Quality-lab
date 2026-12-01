import asyncio

import httpx

from qualitylab.app import create_app


def request(app, method, path, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_health_and_manuals(tmp_path):
    app = create_app(tmp_path / "api-runs.db")
    assert request(app, "GET", "/api/health").json()["status"] == "ok"
    manuals = request(app, "GET", "/api/manuals").json()
    assert len(manuals) == 2
    assert all(item["kind"] == "fictional demo manual" for item in manuals)


def test_ask_defaults_to_deterministic_demo(tmp_path):
    app = create_app(tmp_path / "api-runs.db")
    response = request(
        app, "POST", "/api/ask", json={"question": "How long is the demo_fan warranty?"}
    )
    assert response.status_code == 200
    result = response.json()
    assert "no LLM used" in result["mode"]
    assert result["citations"][0]["source_id"] == "demo_fan#warranty"


def test_evaluation_creates_real_history_record(tmp_path):
    app = create_app(tmp_path / "api-runs.db")
    assert request(app, "GET", "/api/runs").json() == []
    run = request(app, "POST", "/api/evaluations", json={"mode": "demo"}).json()
    history = request(app, "GET", "/api/runs").json()
    assert history[0]["run_id"] == run["run_id"]
    detail = request(app, "GET", f"/api/runs/{run['run_id']}").json()
    assert len(detail["cases"]) == run["total_cases"]


def test_llm_mode_does_not_silently_fall_back(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app = create_app(tmp_path / "api-runs.db")
    response = request(
        app,
        "POST",
        "/api/ask",
        json={"question": "What is the fan warranty?", "mode": "llm"},
    )
    assert response.status_code == 400
    assert "OPENAI_API_KEY" in response.json()["detail"]
