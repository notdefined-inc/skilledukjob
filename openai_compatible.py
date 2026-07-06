import json
import re
from dataclasses import dataclass
from urllib.parse import urlparse

import requests


_JSON_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.IGNORECASE | re.DOTALL)
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class OpenAICompatibleError(ValueError):
    """Safe-to-display provider configuration or response error."""


@dataclass(frozen=True, repr=False)
class OpenAICompatibleConfig:
    base_url: str
    api_key: str
    model: str
    json_mode: bool = False
    timeout: int = 180

    def __post_init__(self):
        parsed = urlparse(str(self.base_url).strip())
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise OpenAICompatibleError("Provider base URL must be an absolute HTTP URL")
        if parsed.scheme == "http" and parsed.hostname not in _LOOPBACK_HOSTS:
            raise OpenAICompatibleError("Provider base URL must use HTTPS")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise OpenAICompatibleError(
                "Provider base URL cannot contain credentials, a query or a fragment"
            )
        if not str(self.api_key).strip() or len(str(self.api_key)) > 2_048:
            raise OpenAICompatibleError("Provider API key is missing or invalid")
        model = str(self.model).strip()
        if not model or len(model) > 200 or any(ord(char) < 32 for char in model):
            raise OpenAICompatibleError("Provider model is missing or invalid")
        if not isinstance(self.timeout, int) or not 5 <= self.timeout <= 300:
            raise OpenAICompatibleError("Provider timeout must be between 5 and 300 seconds")

    @property
    def chat_completions_url(self):
        base = str(self.base_url).strip().rstrip("/")
        if base.casefold().endswith("/chat/completions"):
            return base
        return base + "/chat/completions"

    def __repr__(self):
        return (
            "OpenAICompatibleConfig("
            f"base_url={self.base_url!r}, api_key=<redacted>, model={self.model!r}, "
            f"json_mode={self.json_mode!r}, timeout={self.timeout!r})"
        )


class OpenAICompatibleClient:
    def __init__(self, config, *, transport=None):
        self._config = config
        self._transport = transport or _request_json

    def complete_json(self, *, system_prompt, user_payload):
        system_text = str(system_prompt or "").strip()
        if not system_text or len(system_text) > 20_000:
            raise OpenAICompatibleError("System prompt is missing or too large")
        try:
            user_text = json.dumps(user_payload, ensure_ascii=False, separators=(",", ":"))
        except (TypeError, ValueError) as error:
            raise OpenAICompatibleError("Provider input could not be encoded") from error
        if len(user_text) > 160_000:
            raise OpenAICompatibleError("Resume and job description input is too large")

        payload = {
            "model": str(self._config.model).strip(),
            "messages": [
                {"role": "system", "content": system_text},
                {"role": "user", "content": user_text},
            ],
        }
        if self._config.json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Authorization": "Bearer " + str(self._config.api_key).strip(),
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        try:
            response = self._transport(
                self._config.chat_completions_url,
                headers,
                payload,
                self._config.timeout,
            )
        except OpenAICompatibleError:
            raise
        except Exception as error:
            raise OpenAICompatibleError("The language-model request failed") from error

        content = _response_content(response)
        fence = _JSON_FENCE.match(content.strip())
        if fence:
            content = fence.group(1)
        try:
            result = json.loads(content)
        except (TypeError, json.JSONDecodeError) as error:
            raise OpenAICompatibleError("The model did not return valid JSON") from error
        if not isinstance(result, dict):
            raise OpenAICompatibleError("The model JSON response must be an object")
        return result


def _request_json(url, headers, payload, timeout):
    response = None
    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=(min(timeout, 10), timeout),
            stream=True,
        )
        response.raise_for_status()
        if hasattr(response.raw, "decode_content"):
            response.raw.decode_content = True
        content = response.raw.read(2_000_001)
    except requests.exceptions.HTTPError as error:
        status = getattr(error.response, "status_code", None)
        if status is None and response is not None:
            status = response.status_code
        raise OpenAICompatibleError(
            f"The language-model provider returned HTTP {status or 'error'}"
        ) from error
    except requests.exceptions.ReadTimeout as error:
        raise OpenAICompatibleError(
            f"The model did not finish within {timeout} seconds. Increase the "
            "Generation timeout and try again"
        ) from error
    except requests.exceptions.ConnectTimeout as error:
        raise OpenAICompatibleError(
            "Timed out while connecting to the language-model provider"
        ) from error
    except requests.exceptions.Timeout as error:
        raise OpenAICompatibleError(
            "The language-model request timed out"
        ) from error
    except requests.exceptions.ConnectionError as error:
        raise OpenAICompatibleError(
            "Could not connect to the language-model provider"
        ) from error
    except requests.exceptions.RequestException as error:
        raise OpenAICompatibleError("The language-model request failed") from error
    finally:
        if response is not None:
            response.close()
    if len(content) > 2_000_000:
        raise OpenAICompatibleError("The language-model response was unexpectedly large")
    try:
        result = json.loads(content.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise OpenAICompatibleError("The provider returned invalid JSON") from error
    if not isinstance(result, dict):
        raise OpenAICompatibleError("The provider returned an unexpected response")
    return result


def _response_content(response):
    try:
        content = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise OpenAICompatibleError(
            "The provider response did not contain an assistant message"
        ) from error
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_parts = [
            str(part.get("text", ""))
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        ]
        if text_parts:
            return "".join(text_parts)
    raise OpenAICompatibleError("The provider assistant message was not text")
