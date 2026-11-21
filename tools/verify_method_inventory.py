"""Verify archived method source hashes. Optionally compare the original research workspace."""
import argparse
from collections import Counter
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


def section_bytes(path, bounds):
    first, last = bounds
    lines = path.read_bytes().splitlines(keepends=True)
    if not 1 <= first <= last <= len(lines):
        raise ValueError(f"Original section range {bounds} is outside {path}")
    return b"".join(lines[first - 1:last])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, help="Original project root containing cot_harvest and review")
    args = parser.parse_args()
    manifest = json.loads(INVENTORY.read_text())
    rows = manifest["project_python"]
    if dict(Counter(r["coverage"] for r in rows)) != manifest["counts"]:
        raise ValueError("Coverage totals disagree with the file inventory")
    if len(rows) != len({row["source"] for row in rows}):
        raise ValueError("Duplicate source path in the inventory")
    if args.workspace and project_scripts(args.workspace) != {row["source"] for row in rows}:
        raise ValueError("Project source filenames differ from the snapshot")
    exact = sections = canonical_paths = canonical_sections = 0
    for row in rows:
        source = row["source"]
        if args.workspace and digest(args.workspace / source) != row["source_sha256"]:
            raise ValueError(f"Original source changed: {source}")
        if not row["verbatim"]:
            if row.get("canonical_implementation") != source or not (ROOT / source).is_file():
                raise ValueError(f"Missing implementation at the original path: {source}")
            canonical_paths += 1
        for path in row["implementations"] + row["evidence"]:
            if not (ROOT / path).is_file():
                raise FileNotFoundError(path)
        for entry in row.get("original_sections", []):
            exported = section_bytes(ROOT / entry["path"], entry["archived_lines"])
            if sha256(exported).hexdigest() != entry["sha256"]:
                raise ValueError(f"Changed archived section: {source} {entry['name']}")
            if args.workspace and section_bytes(args.workspace / source, entry["source_lines"]) != exported:
                raise ValueError(f"Section differs from local original: {source} {entry['name']}")
            if "canonical_lines" in entry:
                if section_bytes(ROOT / source, entry["canonical_lines"]) != exported:
                    raise ValueError(f"Original bytes changed at canonical path: {source} {entry['name']}")
                canonical_sections += 1
            sections += 1
        if row["verbatim"]:
            if digest(ROOT / row["verbatim"]) != row["source_sha256"]:
                raise ValueError(f"Archival copy differs from original: {source}")
            exact += 1
    print(f"{len(rows)} project scripts accounted for, {exact} with an exact source copy, "
          f"{canonical_paths} adapted implementations at their original paths. "
          f"Verified {sections} archival sections, {canonical_sections} also verbatim at the original paths.")


if __name__ == "__main__":
    main()
