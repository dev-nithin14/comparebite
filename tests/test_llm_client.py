"""Tests for GroqLLMClient and prompt builders."""

from types import SimpleNamespace

from src.llm.client import GroqLLMClient
from src.llm.prompts import build_comparison_prompt, build_drawback_prompt, build_food_feedback_prompt


def test_prompt_builders_include_grounding_data():
    meta_a = {"name": "Mane Thindi", "location": "Jayanagar", "rate": 4.5, "votes": 500}
    meta_b = {"name": "Bengaluru Coffee House", "location": "Jayanagar", "rate": 4.1, "votes": 300}
    reviews_a = [{"review_rating": "Rated 5.0", "review_text": "Crispy masala dosa."}]
    reviews_b = [{"review_rating": "Rated 4.0", "review_text": "Good filter coffee."}]

    dimensions_a = {"food": {"evidence": reviews_a}}
    dimensions_b = {"food": {"evidence": reviews_b}}
    comp_prompt = build_comparison_prompt(meta_a, dimensions_a, meta_b, dimensions_b, "breakfast")
    assert "Mane Thindi" in comp_prompt
    assert "Bengaluru Coffee House" in comp_prompt
    assert "Crispy masala dosa." in comp_prompt
    assert "User Preference: breakfast" in comp_prompt
    assert "Food evidence" in comp_prompt
    assert "Service evidence" in comp_prompt
    assert "Insufficient evidence" in comp_prompt
    assert "Do not name a winner" in comp_prompt

    drawback_prompt = build_drawback_prompt(meta_a, reviews_a)
    assert "Mane Thindi" in drawback_prompt

    food_prompt = build_food_feedback_prompt("Masala Dosa", reviews_a)
    assert "Masala Dosa" in food_prompt


def test_llm_client_missing_key_fallback(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    client = GroqLLMClient(api_key=None)
    assert not client.is_available
    out = client.generate("Compare A and B")
    assert "unavailable" in out.lower()


def test_llm_client_mocked_success():
    fake_response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="Balanced comparison result."))]
    )
    fake_groq = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: fake_response))
    )
    client = GroqLLMClient(client=fake_groq)
    assert client.is_available
    assert client.generate("Compare A and B") == "Balanced comparison result."


def test_llm_client_json_mode_requests_structured_output():
    captured = {}
    fake_response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"intent":"system_help"}'))]
    )

    def create(**kwargs):
        captured.update(kwargs)
        return fake_response

    fake_groq = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    client = GroqLLMClient(client=fake_groq)

    assert client.generate_json("plan this", "system rules") == '{"intent":"system_help"}'
    assert captured["model"] == "openai/gpt-oss-20b"
    assert captured["response_format"] == {"type": "json_object"}
