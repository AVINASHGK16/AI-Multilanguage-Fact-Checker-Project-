"""Download the exact IndicXNLI forward training/dev files; never substitute test data."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

REPO = "Divyanshu/indicxnli"
REVISION = "8c37a70712aa1cabb03f6d1082ec374f4d6c23bb"
FILES = [f"forward/{split}/xnli_{lang}.json" for split in ("train", "dev") for lang in ("kn", "hi")]


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=Path("training_data/raw"))
    p.add_argument(
        "--acknowledge-research-license",
        action="store_true",
        help="Confirm review of dataset non-commercial research terms",
    )
    a = p.parse_args()
    if not a.acknowledge_research_license:
        p.error("Review the IndicXNLI dataset terms and pass --acknowledge-research-license")
    from huggingface_hub import HfApi, hf_hub_download

    api = HfApi()
    repo = api.repo_info(repo_id=REPO, repo_type="dataset", revision=REVISION, files_metadata=True)
    files = {s.rfilename: s for s in (repo.siblings or [])}
    missing = sorted(set(FILES) - set(files))
    if missing:
        raise RuntimeError(
            f"Expected files absent at pinned HF revision: {missing}; no substitutes downloaded"
        )
    a.output.mkdir(parents=True, exist_ok=True)
    manifest = {
        "repository": REPO,
        "revision": REVISION,
        "source": "Hugging Face author dataset",
        "files": {},
    }
    for name in FILES:
        # local_dir preserves the filename tree and avoids copying large files twice.
        path = Path(
            hf_hub_download(
                repo_id=REPO,
                repo_type="dataset",
                revision=REVISION,
                filename=name,
                local_dir=a.output,
            )
        )
        actual_sha = digest(path)
        lfs = getattr(files[name], "lfs", None) or {}
        expected_sha = lfs.get("sha256") if isinstance(lfs, dict) else None
        if expected_sha and actual_sha != expected_sha:
            raise RuntimeError(f"LFS SHA-256 mismatch in {name}")
        manifest["files"][name] = {
            "sha256": actual_sha,
            "bytes": path.stat().st_size,
            "upstream_lfs_sha256": expected_sha,
            "upstream_file_url": f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{name}",
        }
        print(f"Downloaded {name}: {path.stat().st_size:,} bytes, SHA-256 {actual_sha}")
    (a.output / "download_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print("Finished verified pinned download; data preparation is a separate mandatory step.")


if __name__ == "__main__":
    main()
