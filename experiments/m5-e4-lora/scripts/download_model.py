"""Fetch and verify the original pinned M5-E1 model snapshot for offline training."""

from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

MODEL = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"
REVISION = "8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c"
MANIFEST = Path(__file__).resolve().parents[1] / "reference/original_m5_model_manifest.json"


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for buf in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(buf)
    return digest.hexdigest()


def verify(folder: Path) -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest["model_identifier"] != MODEL or manifest["model_version"] != REVISION:
        raise ValueError("Pinned reference model changed")
    for file, info in manifest["verified_snapshot"].items():
        p = folder / file
        if not p.is_file():
            raise FileNotFoundError(f"Missing required pretrained model file: {p}")
        if sha(p) != info["sha256"]:
            raise ValueError(f"Baseline SHA-256 mismatch: {file}")
    print(
        f"Verified all {len(manifest['verified_snapshot'])} baseline files against uploaded M5-E1 manifest"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("model/base"))
    parser.add_argument("--verify-only", action="store_true")
    a = parser.parse_args()
    if not a.verify_only:
        from huggingface_hub import hf_hub_download

        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for fn in manifest["verified_snapshot"]:
            hf_hub_download(repo_id=MODEL, revision=REVISION, filename=fn, local_dir=a.output)
    verify(a.output)


if __name__ == "__main__":
    main()
