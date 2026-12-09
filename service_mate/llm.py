"""Ollama HTTP client for read-only intent interpretation."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
DEFAULT_MODEL = "qwen2.5:3b"
DEFAULT_URL = "http://127.0.0.1:11434"
MAX_RESPONSE_BYTES = 128 * 1024
MODEL_TAG = re.compile(r"[A-Za-z0-9_.:/-]{1,150}")


@dataclass(frozen=True)
class ModelResult:
    content: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_duration_ns: int | None = None
    load_duration_ns: int | None = None
    prompt_eval_duration_ns: int | None = None
    eval_duration_ns: int | None = None
    truncated: bool = False


class ModelError(RuntimeError):
    """Provider error with a safe code and actionable CLI help."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class Interpreter(Protocol):
    def complete(self, text: str, *, repair_code: str | None, timeout: float) -> ModelResult: ...


def _metric(payload: dict, key: str) -> int | None:
    value = payload.get(key)
    return value if type(value) is int and value >= 0 else None


@dataclass(frozen=True)
class ModelSettings:
    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_URL
    prompt: str = "v2"
    few_shot: bool = False
    temperature: float = 0.0
    seed: int = 34


def _request(base_url: str, endpoint: str, timeout: float, payload: dict | None = None) -> dict:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        base_url.rstrip("/") + endpoint,
        data=body,
        headers={"Content-Type": "application/json"} if body is not None else {},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        raise ModelError("HTTP_ERROR", f"Ollama returned HTTP {error.code}.") from error
    except TimeoutError as error:
        raise ModelError("TIMEOUT", "Ollama took too long to respond.") from error
    except (URLError, OSError) as error:
        raise ModelError("UNREACHABLE", "Could not contact Ollama. Check that it is running.") from error
    try:
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("response too large")
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("expected a JSON object")
    except (ValueError, RecursionError) as error:
        raise ModelError("INVALID_PROVIDER_RESPONSE", "Ollama returned an invalid response.") from error
    return parsed

def measure_prompt_tokens(settings: ModelSettings, prompt: str, *, timeout: float = 120) -> int:
    """Measure a standalone prompt with the selected Ollama model."""
    result = _request(settings.base_url, "/api/generate", timeout, {
        "model": settings.model,
        "prompt": prompt,
        "raw": True,
        "stream": False,
        "options": {"num_predict": 1, "temperature": 0},
    })
    count = _metric(result, "prompt_eval_count")
    if count is None:
        raise ModelError("TOKEN_COUNT_UNAVAILABLE", "Ollama did not report a prompt token count.")
    return count


def list_installed_models(base_url: str) -> tuple[str, ...]:
    entries = _request(base_url, "/api/tags", timeout=5).get("models")
    if not isinstance(entries, list):
        raise ModelError("INVALID_PROVIDER_RESPONSE", "Ollama did not return a model list.")
    names = set()
    for entry in entries:
        if isinstance(entry, dict):
            name = entry.get("name") or entry.get("model")
            if isinstance(name, str) and MODEL_TAG.fullmatch(name):
                names.add(name)
    return tuple(sorted(names, key=str.casefold))


class OllamaInterpreter:
    def __init__(self, settings: ModelSettings):
        self.settings = settings
        self.system = (PROMPTS / f"system_{settings.prompt}.txt").read_text(encoding="utf-8").strip()
        if settings.few_shot:
            examples_file = "few_shot_examples.json" if settings.prompt == "v3" else "few_shot_examples_v1v2.json"
            examples = (PROMPTS / examples_file).read_text(encoding="utf-8")
            self.system += "\n\nExamples of inputs and corresponding plans:\n" + examples
        self.prompt_hash = sha256(self.system.encode("utf-8")).hexdigest()

    def check_available(self) -> None:
        target = self.settings.model
        last_component = target.rsplit("/", 1)[-1]
        accepted = {target} if ":" in last_component else {target, target + ":latest"}
        if not accepted.intersection(list_installed_models(self.settings.base_url)):
            raise ModelError("MODEL_NOT_INSTALLED", f"Model {target} is missing. Run 'ollama pull {target}'.")

    def complete(self, text: str, *, repair_code: str | None, timeout: float) -> ModelResult:
        messages = [{"role": "system", "content": self.system}]
        if repair_code is not None:
            messages.append({
                "role": "system",
                "content": f"Previous plan rejected with {repair_code}. Re-read the request. "
                           "Return one valid JSON plan using only grounded fields.",
            })
        messages.append({"role": "user", "content": text})
        result = _request(self.settings.base_url, "/api/chat", timeout, {
            "model": self.settings.model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "options": {
                "num_ctx": 8192,
                "num_predict": 512,
                "temperature": self.settings.temperature,
                "seed": self.settings.seed,
            },
        })
        message = result.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ModelError("INVALID_PROVIDER_RESPONSE", "Ollama did not return model text.")
        return ModelResult(
            content=message["content"],
            input_tokens=_metric(result, "prompt_eval_count"),
            output_tokens=_metric(result, "eval_count"),
            total_duration_ns=_metric(result, "total_duration"),
            load_duration_ns=_metric(result, "load_duration"),
            prompt_eval_duration_ns=_metric(result, "prompt_eval_duration"),
            eval_duration_ns=_metric(result, "eval_duration"),
            truncated=result.get("done_reason") == "length",
        )
