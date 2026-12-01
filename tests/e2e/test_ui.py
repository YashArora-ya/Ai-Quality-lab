"""Playwright smoke test. Opt in locally with RUN_E2E=1."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest


pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    if os.getenv("RUN_E2E") != "1":
        pytest.skip("Set RUN_E2E=1 after installing Playwright Chromium")

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = os.environ.copy()
    env["QUALITYLAB_DB"] = str(tmp_path_factory.mktemp("e2e") / "runs.db")
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "qualitylab.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            urllib.request.urlopen(f"{url}/api/health", timeout=1).read()
            break
        except Exception:
            if process.poll() is not None:
                raise RuntimeError("The test web server exited before it became ready")
            time.sleep(0.1)
    else:
        process.terminate()
        raise RuntimeError("The test web server did not become ready")

    yield url
    process.terminate()
    process.wait(timeout=10)


def test_beginner_journey_in_browser(live_server):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(live_server)
        assert page.title() == "AI QualityLab"
        page.get_by_text("No evaluation has been run in this browser session.").wait_for()

        page.get_by_role("button", name="Ask").click()
        page.get_by_text("Answer complete.").wait_for()
        assert "24-month" in page.locator("#answer-card").inner_text()
        assert "no LLM used" in page.locator("#answer-card").inner_text()

        page.get_by_role("button", name="Run deterministic checks").click()
        page.get_by_text("Evaluation finished and saved to SQLite.").wait_for()
        assert "6 / 6 passed" in page.locator("#evaluation-result").inner_text()
        browser.close()

