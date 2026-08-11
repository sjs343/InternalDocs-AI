import uuid

from fastapi.testclient import TestClient

import app.api.conversations as conversations_module
from app.db.session import get_db
from app.main import app


def _signup_and_get_auth_headers(client: TestClient) -> dict:
    email = f"api-test-{uuid.uuid4()}@example.com"
    response = client.post("/auth/signup", json={"email": email, "password": "correcthorsebattery"})
    assert response.status_code == 201, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_ask_persists_messages_without_calling_the_real_llm(db_session, monkeypatch):
    """Mocks answer_question entirely — this test is about the API/DB wiring
    (endpoint -> RAG pipeline -> message persistence), not about whether
    Groq produces a good answer. Running it never needs a real GROQ_API_KEY
    or network access, which matters for CI.
    """
    mock_sources = [{"document_id": 1, "filename": "mock.txt", "location": None, "snippet": "..."}]

    def fake_answer_question(db, kb_id, question, history):
        return "Mocked answer.", mock_sources

    monkeypatch.setattr(conversations_module, "answer_question", fake_answer_question)

    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)
    try:
        headers = _signup_and_get_auth_headers(client)

        kb_response = client.post("/knowledge-bases", json={"name": "TestApiKB"}, headers=headers)
        assert kb_response.status_code == 201
        kb_id = kb_response.json()["id"]

        conversation_response = client.post(f"/knowledge-bases/{kb_id}/conversations", headers=headers)
        assert conversation_response.status_code == 201
        conversation_id = conversation_response.json()["id"]

        ask_response = client.post(
            f"/conversations/{conversation_id}/ask",
            json={"question": "How many leave days?"},
            headers=headers,
        )
        assert ask_response.status_code == 200
        body = ask_response.json()
        assert body["answer"] == "Mocked answer."
        assert body["sources"] == mock_sources

        messages_response = client.get(f"/conversations/{conversation_id}/messages", headers=headers)
        assert messages_response.status_code == 200
        messages = messages_response.json()
        assert [m["role"] for m in messages] == ["user", "assistant"]
        assert messages[0]["content"] == "How many leave days?"
        assert messages[1]["content"] == "Mocked answer."
    finally:
        app.dependency_overrides.clear()


def test_ask_in_unknown_conversation_returns_404(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)
    try:
        headers = _signup_and_get_auth_headers(client)
        response = client.post("/conversations/999999/ask", json={"question": "test?"}, headers=headers)
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_ask_without_auth_returns_401(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)
    try:
        response = client.post("/conversations/1/ask", json={"question": "test?"})
        assert response.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_cannot_access_another_users_knowledge_base(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)
    try:
        alice_headers = _signup_and_get_auth_headers(client)
        bob_headers = _signup_and_get_auth_headers(client)

        kb_response = client.post("/knowledge-bases", json={"name": "AlicePrivate"}, headers=alice_headers)
        kb_id = kb_response.json()["id"]

        bob_get = client.get(f"/knowledge-bases/{kb_id}", headers=bob_headers)
        assert bob_get.status_code == 404

        bob_list = client.get("/knowledge-bases", headers=bob_headers)
        assert bob_list.json() == []
    finally:
        app.dependency_overrides.clear()
