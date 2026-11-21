"""Original task loading and raw turn journaling. See the source inventory for exact ranges."""
import json
from pathlib import Path
import threading
import uuid

OPENROUTER_MODELS = {
    "astra": "openai/gpt-6-astra",
    "sol": "openai/gpt-6.1-sol",
    "gemini": "google/gemini-3.8-flash",
    "argon": "google/gemini-4-argon",
}


_print_lock = threading.Lock()


class RawCaptureError(Exception):
    """Persisting a received text turn failed."""


class RawTextJournal:
    def __init__(self, out_path: Path):
        self.path = out_path.with_name(out_path.name + ".raw.jsonl")
        self.run_id = uuid.uuid4().hex
        self.lock = threading.Lock()

    def append(self, donor, task_id, attempt, mode, turn):
        record = {"run_id": self.run_id, "donor": donor, "model": OPENROUTER_MODELS[donor],
                  "task_id": task_id, "attempt": attempt, "mode": mode, **turn}
        try:
            with self.lock, self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
        except OSError as exc:
            raise RawCaptureError(f"Could not save raw text to {self.path}") from exc


def log(*a):
    with _print_lock:
        print(*a, flush=True)


def load_tasks(path: str) -> list[dict]:
    tasks = []
    for i, line in enumerate(Path(path).read_text().splitlines()):
        line = line.strip()
        if not line:
            continue
        if line.startswith("{"):
            obj = json.loads(line)
            tasks.append({"id": obj.get("id", f"task-{i}"), "prompt": obj["prompt"]})
        else:
            tasks.append({"id": f"task-{i}", "prompt": line})
    return tasks
