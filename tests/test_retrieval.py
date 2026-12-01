from qualitylab.answering import AnswerService, DEMO_LABEL
from qualitylab.retrieval import ManualStore


def test_manuals_are_explicitly_fictional():
    manuals = ManualStore().list_manuals()
    assert {item["product_id"] for item in manuals} == {"demo_fan", "demo_mixer"}
    assert all(item["kind"] == "fictional demo manual" for item in manuals)


def test_retrieval_finds_fan_warranty():
    result = ManualStore().search("How long is the demo_fan warranty?")[0]
    assert result.chunk.source_id == "demo_fan#warranty"
    assert "24-month" in result.chunk.text


def test_unknown_demo_product_does_not_borrow_an_answer():
    answer = AnswerService().ask("What filter does demo_toaster use?")
    assert "couldn't find" in answer.answer
    assert answer.citations == []
    assert answer.mode == DEMO_LABEL


def test_real_llm_mode_requires_explicit_credentials(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    try:
        AnswerService().ask("How long is the demo_fan warranty?", mode="llm")
    except RuntimeError as exc:
        assert "OPENAI_API_KEY" in str(exc)
    else:
        raise AssertionError("real LLM mode should not run without explicit credentials")
