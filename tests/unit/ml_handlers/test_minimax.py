import json
from pathlib import Path
from unittest.mock import Mock

import httpx
import pandas as pd
import pytest
from openai import AuthenticationError, OpenAI

from mindsdb.integrations.handlers import minimax_handler as integration
from mindsdb.integrations.handlers.minimax_handler import minimax_handler


@pytest.fixture
def storage():
    values = {}
    model = Mock()
    model.json_set.side_effect = values.__setitem__
    model.json_get.side_effect = values.__getitem__
    return model


def intercept(monkeypatch, respond):
    def client(**kwargs):
        return OpenAI(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(respond)), max_retries=0)

    monkeypatch.setattr(minimax_handler, "OpenAI", client)


@pytest.mark.parametrize("region,host", [(None, "api.minimax.io"), ("cn", "api.minimaxi.com")])
def test_create_and_predict_with_m4(monkeypatch, storage, region, host):
    requests = []

    def respond(request):
        requests.append(request)
        assert request.url.host == host
        assert request.headers["Authorization"] == "Bearer test-minimax"
        if request.method == "GET":
            assert request.url.path == "/v1/models"
            return httpx.Response(200, json={"object": "list", "data": [{"id": "MiniMax-M4", "object": "model"}]})
        assert request.url.path == "/v1/chat/completions"
        data = json.loads(request.content)
        assert data["model"] == "MiniMax-M4"
        assert data["messages"] == [{"role": "user", "content": "Classify great!"}]
        assert "max_completion_tokens" not in data
        return httpx.Response(
            200,
            json={
                "id": "m4",
                "created": 0,
                "model": data["model"],
                "object": "chat.completion",
                "choices": [
                    {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "positive"}}
                ],
            },
        )

    intercept(monkeypatch, respond)
    monkeypatch.setenv("OPENAI_API_KEY", "wrong-provider")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.example.test/v1")
    connection = {"minimax_api_key": "test-minimax"}
    if region:
        connection["region"] = region
    engine = Mock()
    engine.get_connection_args.return_value = connection
    assert integration.import_error is None
    assert integration.creation_args["minimax_api_key"]["secret"]
    assert integration.model_using_args["minimax_api_key"]["secret"]
    handler = integration.Handler(storage, engine)
    handler.create_engine(connection)
    handler.create("sentiment", {"using": {"prompt_template": "Classify {{text}}!"}})
    result = handler.predict(pd.DataFrame({"text": ["great", None]}, index=[6, 8]))
    assert result["sentiment"].tolist() == ["positive", None]
    assert [request.method for request in requests] == ["GET", "POST"]


def test_question_column_and_explicit_model(monkeypatch, storage):
    def respond(request):
        assert request.url.host == "api.minimax.io"
        assert request.headers["Authorization"] == "Bearer from-env"
        data = json.loads(request.content)
        assert data["model"] == "MiniMax-M3.1-Flash"
        assert data["max_completion_tokens"] == 1024
        assert data["messages"] == [{"role": "user", "content": "hello"}]
        return httpx.Response(
            200,
            json={
                "id": "flash",
                "created": 0,
                "model": data["model"],
                "object": "chat.completion",
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "hi"}}],
            },
        )

    intercept(monkeypatch, respond)
    monkeypatch.setenv("MINIMAX_API_KEY", "from-env")
    engine = Mock()
    engine.get_connection_args.return_value = {}
    handler = integration.Handler(storage, engine)
    handler.create("reply", {"using": {"model_name": "MiniMax-M3.1-Flash", "question_column": "q", "max_tokens": 1024}})
    assert handler.predict(pd.DataFrame({"q": [None, "hello"]}))["reply"].tolist() == [None, "hi"]


@pytest.mark.parametrize(
    "settings", [{}, {"question_column": "q", "prompt_template": "{{q}}"}, {"question_column": "q", "max_tokens": 0}]
)
def test_invalid_model_settings_are_not_saved(storage, settings):
    with pytest.raises(ValueError):
        integration.Handler(storage, Mock()).create("answer", {"using": settings})
    storage.json_set.assert_not_called()


def test_invalid_region_fails_before_sending_credentials(monkeypatch, storage):
    with pytest.raises(ValueError, match="region"):
        integration.Handler(storage, Mock()).create_engine(
            {"region": "https://example.test", "minimax_api_key": "test"}
        )


def test_engine_creation_propagates_authentication_error(monkeypatch, storage):
    intercept(monkeypatch, lambda request: httpx.Response(401, json={"error": {"message": "invalid key"}}))
    with pytest.raises(AuthenticationError):
        integration.Handler(storage, Mock()).create_engine({"minimax_api_key": "invalid"})


def test_engine_argument_discovery():
    from mindsdb.interfaces.database.integrations import IntegrationController

    # The SQL registry reads provider declarations with its static parser before importing an optional handler.
    controller = IntegrationController.__new__(IntegrationController)
    info = controller._get_handler_info(Path(integration.__file__).parent)
    assert info["name"] == "minimax"
    assert info["class_type"] == "ml"
    assert info["connection_args"]["creation_args"] == integration.creation_args
