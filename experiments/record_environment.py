"""Record Task 5 host, provider, model and prompt metadata."""

import argparse
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys

from service_mate.llm import DEFAULT_URL, ModelError, ModelSettings, OllamaInterpreter, _request


def windows_hardware():
    """Collect Windows hardware details when PowerShell can provide them."""
    expression = """
    $task5Cpu = Get-CimInstance Win32_Processor
    $task5Gpu = Get-CimInstance Win32_VideoController
    $task5Computer = Get-CimInstance Win32_ComputerSystem
    @{
        cpu = @($task5Cpu | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors)
        gpu = @($task5Gpu | Select-Object Name,AdapterRAM)
        ram_bytes = $task5Computer.TotalPhysicalMemory
    } | ConvertTo-Json -Compress -Depth 4
    """
    try:
        output = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", expression], timeout=20)
        return json.loads(output.decode("utf-8-sig"))
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def record(models, prompt, base_url, *, few_shot):
    """Record the hardware, Ollama models, and prompt metadata needed to reproduce a run."""
    tags = _request(base_url, "/api/tags", timeout=10)["models"]
    installed = {entry["name"]: entry for entry in tags}
    hardware = windows_hardware() if platform.system() == "Windows" else {}
    if not hardware:
        hardware = {"cpu": platform.processor() or None, "logical_cores": os.cpu_count(), "gpu": None, "ram_bytes": None}
    records = []
    missing = []
    for model in models:
        entry = installed.get(model)
        if entry is None:
            missing.append(model)
            continue
        shown = _request(base_url, "/api/show", timeout=10, payload={"model": model})
        details = shown.get("details", entry.get("details", {}))
        info = shown.get("model_info", {})
        architecture = info.get("general.architecture", details.get("family"))
        records.append({
            "tag": model, "digest": entry.get("digest"), "family": details.get("family"),
            "parameter_size": details.get("parameter_size"), "parameter_count": info.get("general.parameter_count"),
            "quantization": details.get("quantization_level"), "model_context_length": info.get(f"{architecture}.context_length"),
            "format": details.get("format"),
        })
    settings = ModelSettings(prompt=prompt, few_shot=few_shot, base_url=base_url)
    interpreter = OllamaInterpreter(settings)
    return {
        "os": platform.platform(), "hardware": hardware, "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
        "ollama": _request(base_url, "/api/version", timeout=10)["version"],
        "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "prompt": prompt, "few_shot": few_shot, "system_prompt_sha256": interpreter.prompt_hash,
        "context_tokens": settings.context_tokens, "trim_policy": settings.trim_policy,
        "inference_client": "Ollama HTTP", "request_batch_size": 1, "parallel_client_requests": 1,
        "models": records, "missing_models": missing,
    }


def main():
    """Write an environment snapshot for the specified models and prompt version."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=["qwen2.5:3b", "llama3.2:3b"])
    parser.add_argument("--prompt", default="v5", choices=("v5", "v6"))
    parser.add_argument("--few-shot", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--out", type=Path, default=Path("experiments/results/task5/environment.json"))
    args = parser.parse_args()
    try:
        data = record(args.models, args.prompt, os.environ.get("OLLAMA_BASE_URL") or DEFAULT_URL,
                      few_shot=args.few_shot)
    except (OSError, KeyError, ModelError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    for model in data["missing_models"]:
        print(f"Install {model} with ollama pull {model}")
    print(args.out)


if __name__ == "__main__":
    main()
