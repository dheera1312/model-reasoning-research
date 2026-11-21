"""Create a private external workspace for fresh Astra math experiments."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from shutil import copyfile


HERE = Path(__file__).resolve().parent
STUDIES = (
    "astra-executed-step", "astra-same-call-witness", "astra-hash-only",
    "astra-large-commitment", "astra-factor-ladder", "astra-dense-49",
    "astra-prime-gaps-control",
)
MARKER = ".astra-private-workspace.json"


def safe_label(label):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", label):
        raise ValueError("Run labels may contain letters, digits, hyphens and underscores.")
    return label


def ensure_isolated(script):
    base = Path(script).resolve().parents[2]
    marker = base / MARKER
    if not marker.is_file() or json.loads(marker.read_text()).get("directory") != str(base):
        raise SystemExit("Use run_workspace.py to create an external run directory, then invoke its copy of this script.")
    if any((p / ".git").exists() for p in (base, *base.parents)):
        raise SystemExit("Fresh API experiments must run outside Git worktrees.")
    os.umask(0o077)


def initialize(destination, proof=None):
    base = destination.expanduser().resolve()
    archive = HERE.parents[1]
    if base == archive or archive in base.parents or any((p / ".git").exists() for p in (base, *base.parents)):
        raise ValueError("Choose a new directory outside the archive and other Git worktrees.")
    if proof is not None and not proof.is_file():
        raise FileNotFoundError(proof)
    os.umask(0o077)
    base.mkdir(mode=0o700, parents=True, exist_ok=False)
    (base / MARKER).write_text(json.dumps({"directory": str(base)}, indent=2) + "\n")
    (base / ".gitignore").write_text("*\n")
    review = base / "review"

    def copy(src, target):
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(src, target)

    copy(HERE / "run_workspace.py", review / "astra-sample/run_workspace.py")
    for name in STUDIES:
        source = HERE.parent / name
        (review / name / "runs").mkdir(parents=True, exist_ok=True)
        for pattern in ("**/*.py", "*plan.md"):
            for f in source.glob(pattern):
                copy(f, review / name / f.relative_to(source))
    gap = HERE.parent / "astra-prime-gaps-control"
    for filename in ("buyer/research-question.txt", "buyer/discovery-question.txt", "buyer/follow-up.txt",
                     "reference/key.json", "reference/key.sha256"):
        copy(gap / filename, review / gap.name / filename)
    if proof is not None:
        copy(proof, review / gap.name / "buyer/proof.txt")
    dense = review / "astra-dense-49"
    for pub in sorted((HERE.parent / "astra-factor-ladder/cases").glob("*/public.json")):
        copy(pub, dense / "prior-public" / (pub.parent.name + ".json"))
    hashes = {name: sha256((dense / name).read_bytes()).hexdigest()
              for name in ("plan.md", "experiment.py", "buyer_dense.py", "grade.py", "evaluate.py")}
    (dense / "protocol-hashes.json").write_text(json.dumps(hashes, indent=2) + "\n")
    return base


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new directory outside Git worktrees")
    parser.add_argument("--public-proof", type=Path, help="published proof text for the optional prime-gap control")
    args = parser.parse_args()
    print(initialize(args.destination, args.public_proof))
