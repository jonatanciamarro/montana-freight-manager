from __future__ import annotations

import json

from fastapi.testclient import TestClient


class TestAssistant:
    def test_context_aggregates_without_pii(
        self, app, auth_client: TestClient, customer: dict
    ) -> None:
        from app.assistant import build_context

        with app.state.session_factory() as session:
            context = build_context(session)
        text = json.dumps(context, ensure_ascii=False, default=str)
        assert "19 99999-0000" not in text
        assert "document" not in text.lower()
        assert "financeiro" in context
        assert "veiculos" in context

    def test_local_fallback_when_no_api_key(self, auth_client: TestClient) -> None:
        response = auth_client.post(
            "/api/assistant/ask", json={"question": "Quanto ganhei esta semana?"}
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["source"] == "local"
        assert body["answer"]

    def test_llm_path(self, auth_client: TestClient, monkeypatch) -> None:
        import app.assistant as assistant

        monkeypatch.setattr(
            assistant,
            "_call_llm",
            lambda question, context, settings: "Resposta do modelo",
        )
        response = auth_client.post(
            "/api/assistant/ask", json={"question": "Qual veiculo rende mais?"}
        )
        body = response.json()
        assert body["source"] == "llm"
        assert body["answer"] == "Resposta do modelo"

    def test_question_validation(self, auth_client: TestClient) -> None:
        assert auth_client.post("/api/assistant/ask", json={"question": "oi"}).status_code == 422
