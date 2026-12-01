const byId = (id) => document.getElementById(id);

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Request failed");
  return data;
}

function escapeHtml(value) {
  const node = document.createElement("div");
  node.textContent = String(value);
  return node.innerHTML;
}

byId("ask-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button");
  const card = byId("answer-card");
  button.disabled = true;
  byId("answer-status").textContent = "Searching the fictional manuals…";
  card.classList.add("hidden");
  try {
    const result = await api("/api/ask", {
      method: "POST",
      body: JSON.stringify({ question: byId("question").value, mode: byId("answer-mode").value }),
    });
    const citations = result.citations.length
      ? result.citations.map((item) => `<li><code>${escapeHtml(item.source_id)}</code> — ${escapeHtml(item.title)}, ${escapeHtml(item.section)}</li>`).join("")
      : "<li>No source matched; the system abstained.</li>";
    card.innerHTML = `<span class="mode">${escapeHtml(result.mode)}</span><p>${escapeHtml(result.answer)}</p><h3>Retrieved sources</h3><ul class="citation">${citations}</ul>`;
    card.classList.remove("hidden");
    byId("answer-status").textContent = "Answer complete.";
  } catch (error) {
    byId("answer-status").textContent = `Error: ${error.message}`;
  } finally {
    button.disabled = false;
  }
});

byId("run-evaluation").addEventListener("click", async () => {
  const button = byId("run-evaluation");
  const container = byId("evaluation-result");
  button.disabled = true;
  byId("evaluation-status").textContent = "Running deterministic rules now…";
  container.classList.add("hidden");
  try {
    const run = await api("/api/evaluations", { method: "POST", body: JSON.stringify({ mode: "demo" }) });
    const cases = run.cases.map((item) => `<div class="case"><span class="${item.passed ? "pass" : "fail"}">${item.passed ? "PASS" : "FAIL"}</span> <code>${escapeHtml(item.case_id)}</code></div>`).join("");
    container.innerHTML = `<p class="score">${run.passed_cases} / ${run.total_cases} passed</p><p>Measured with ${escapeHtml(run.check_type)} · dataset ${escapeHtml(run.dataset_version)}</p>${cases}`;
    container.classList.remove("hidden");
    byId("evaluation-status").textContent = "Evaluation finished and saved to SQLite.";
    await loadHistory();
  } catch (error) {
    byId("evaluation-status").textContent = `Error: ${error.message}`;
  } finally {
    button.disabled = false;
  }
});

async function loadHistory() {
  try {
    const runs = await api("/api/runs");
    byId("run-history").innerHTML = runs.length
      ? runs.map((run) => `<div class="case"><strong>${run.passed_cases}/${run.total_cases}</strong> · ${escapeHtml(run.provider_mode)} · dataset ${escapeHtml(run.dataset_version)} · <time>${escapeHtml(new Date(run.created_at).toLocaleString())}</time></div>`).join("")
      : "No saved runs yet.";
  } catch (error) {
    byId("run-history").textContent = `Could not load history: ${error.message}`;
  }
}

loadHistory();

