import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import requests

from openai_compatible import (
    OpenAICompatibleClient,
    OpenAICompatibleConfig,
    OpenAICompatibleError,
    _request_json,
)


class OpenAICompatibleTests(unittest.TestCase):
    def test_read_timeout_reports_slow_model_generation(self):
        with patch(
            "openai_compatible.requests.post",
            side_effect=requests.exceptions.ReadTimeout("private provider detail"),
        ):
            with self.assertRaises(OpenAICompatibleError) as raised:
                _request_json(
                    "https://provider.example/v1/chat/completions",
                    {"Authorization": "Bearer test-key"},
                    {"model": "glm-5.1", "messages": []},
                    180,
                )

        message = str(raised.exception)
        self.assertIn("model did not finish within 180 seconds", message.lower())
        self.assertNotIn("private provider detail", message)

    def test_request_json_does_not_use_hanging_urllib_transport(self):
        content = json.dumps(
            {"choices": [{"message": {"content": "{\"name\":\"Jane\"}"}}]}
        ).encode("utf-8")
        response_object = SimpleNamespace(
            raw=io.BytesIO(content),
            status_code=200,
            raise_for_status=lambda: None,
            close=lambda: None,
        )
        calls = []

        def post(url, **kwargs):
            calls.append((url, kwargs))
            return response_object

        fake_requests = SimpleNamespace(post=post)
        with patch("openai_compatible.requests", fake_requests, create=True), patch(
            "openai_compatible.urlopen",
            side_effect=AssertionError("legacy urllib transport invoked"),
            create=True,
        ):
            response = _request_json(
                "https://provider.example/v1/chat/completions",
                {"Authorization": "Bearer test-key"},
                {"model": "glm-5.1", "messages": []},
                10,
            )

        self.assertEqual(calls[0][1]["json"]["model"], "glm-5.1")
        self.assertTrue(calls[0][1]["stream"])
        self.assertIn("choices", response)

    def test_config_redacts_key_and_normalizes_chat_endpoint(self):
        config = OpenAICompatibleConfig(
            base_url="https://provider.example/v1/",
            api_key="test-secret-key",
            model="example/model",
        )

        self.assertEqual(
            config.chat_completions_url,
            "https://provider.example/v1/chat/completions",
        )
        self.assertNotIn("test-secret-key", repr(config))
        self.assertIn("redacted", repr(config).lower())
        self.assertEqual(config.timeout, 180)

    def test_config_rejects_insecure_remote_or_credentialed_urls(self):
        for url in (
            "http://provider.example/v1",
            "https://user:password@provider.example/v1",
            "https://provider.example/v1?key=value",
        ):
            with self.subTest(url=url):
                with self.assertRaises(OpenAICompatibleError):
                    OpenAICompatibleConfig(url, "key", "model")

        local = OpenAICompatibleConfig("http://127.0.0.1:11434/v1", "key", "model")
        self.assertIn("127.0.0.1", local.chat_completions_url)

    def test_complete_json_builds_compatible_request_and_parses_fenced_json(self):
        captured = {}

        def transport(url, headers, payload, timeout):
            captured.update(
                {"url": url, "headers": headers, "payload": payload, "timeout": timeout}
            )
            return {
                "choices": [
                    {"message": {"content": "```json\n{\"name\": \"Jane\"}\n```"}}
                ]
            }

        client = OpenAICompatibleClient(
            OpenAICompatibleConfig(
                "https://provider.example/v1",
                "test-secret-key",
                "example-model",
                json_mode=True,
            ),
            transport=transport,
        )

        result = client.complete_json(
            system_prompt="Return grounded resume JSON.",
            user_payload={"resume": "Jane's resume", "job_description": "Python role"},
        )

        self.assertEqual(result, {"name": "Jane"})
        self.assertEqual(captured["payload"]["model"], "example-model")
        self.assertEqual(captured["payload"]["messages"][0]["role"], "system")
        self.assertEqual(
            captured["payload"]["response_format"], {"type": "json_object"}
        )
        self.assertEqual(captured["headers"]["Authorization"], "Bearer test-secret-key")

    def test_errors_do_not_echo_provider_exception_or_secret(self):
        def transport(url, headers, payload, timeout):
            raise RuntimeError("request failed for test-secret-key and private resume")

        client = OpenAICompatibleClient(
            OpenAICompatibleConfig(
                "https://provider.example/v1", "test-secret-key", "model"
            ),
            transport=transport,
        )

        with self.assertRaises(OpenAICompatibleError) as raised:
            client.complete_json(system_prompt="System", user_payload={"resume": "private"})

        message = str(raised.exception)
        self.assertNotIn("test-secret-key", message)
        self.assertNotIn("private", message)


if __name__ == "__main__":
    unittest.main()
