"""Verify archived method source hashes. Optionally compare the original research workspace."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "docs" / "fork-method-inventory.json"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def project_scripts(workspace):
    return {
        p.relative_to(workspace).as_posix()
        for p in workspace.rglob("*.py")
        if not any(part.startswith(".") or part in {"__pycache__", "EchoCoT"}
                   for part in p.relative_to(workspace).parts)
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, help="Original project root containing cot_harvest and review")
    args = parser.parse_args()
    rows = json.loads(INVENTORY.read_text())["project_python"]
    if len(rows) != len({row["source"] for row in rows}):
        raise ValueError("Duplicate source path in the inventory")
    if args.workspace and project_scripts(args.workspace) != {row["source"] for row in rows}:
        raise ValueError("Project source filenames differ from the snapshot")
    exact = 0
    for row in rows:
        source = row["source"]
        if args.workspace and digest(args.workspace / source) != row["source_sha256"]:
            raise ValueError(f"Original source changed: {source}")
        for path in row["implementations"] + row["evidence"]:
            if not (ROOT / path).is_file():
                raise FileNotFoundError(path)
        if row["verbatim"]:
            if digest(ROOT / row["verbatim"]) != row["source_sha256"]:
                raise ValueError(f"Archival copy differs from original: {source}")
            exact += 1
    print(f"{len(rows)} project scripts accounted for, {exact} with an exact source copy, "
          f"{len(rows) - exact} without one.")


if __name__ == "__main__":
    main()
