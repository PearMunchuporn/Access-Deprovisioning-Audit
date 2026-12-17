import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen3:1.7b"


KEEP_ALIVE_DURING_RUN = "1m"


def llm_summary_enabled():
    """The AI summary is optional. Set LLM_SUMMARY_ENABLED=false to skip it."""
    return os.getenv("LLM_SUMMARY_ENABLED", "true").strip().lower() not in (
        "0", "false", "no", "off"
    )


def _timeout_seconds():
    try:
        return float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
    except ValueError:
        return 30.0


def generate_response(prompt, system_prompt=None):

    payload = {
        "model": MODEL_NAME,
        "prompt": f"{prompt}\n/no_think",
        "stream": False,
        "keep_alive": KEEP_ALIVE_DURING_RUN,
        # Ask Ollama to return valid JSON only, so extract_json can read it.
        "format": "json",
        "think": False,
        "options": {
            "temperature": 0
        }
    }

    if system_prompt:
        payload["system"] = system_prompt

    request = Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urlopen(request, timeout=_timeout_seconds()) as response:
            result = json.loads(response.read().decode("utf-8"))

        return result["response"]

    except HTTPError as error:
        raise RuntimeError(
            f"Ollama HTTP Error: {error.code} - {error.read().decode()}"
        )

    except URLError as error:
        raise RuntimeError(
            f"Cannot connect to Ollama: {error.reason}"
        )

    except (KeyError, json.JSONDecodeError) as error:
        raise RuntimeError(
            f"Invalid Ollama response: {error}"
        )


def unload_model():
    """Ask Ollama to release the model from memory now (keep_alive = 0).

    Never raises: if Ollama is not running there is nothing to release.
    """
    if not llm_summary_enabled():
        return

    payload = {"model": MODEL_NAME, "keep_alive": 0}

    request = Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urlopen(request, timeout=5):
            pass
    except Exception:
        pass