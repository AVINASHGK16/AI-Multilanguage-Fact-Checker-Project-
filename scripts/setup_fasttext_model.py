"""Download and verify the optional M1-E3 fastText model outside version control."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen

MODEL_URL = "https://dl.fbaipublicfiles.com/fasttext/supervised-models/lid.176.ftz"
MODEL_FILENAME = "lid.176.ftz"
MODEL_SHA256 = "8f3472cfe8738a7b6099e8e999c3cbfae0dcd15696aac7d7738a8039db603e83"
DEFAULT_DESTINATION = Path(".aiml24") / "models" / MODEL_FILENAME


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as artifact:
        for chunk in iter(lambda: artifact.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_model(destination: Path) -> Path:
    """Download to a sibling temporary file and atomically keep only a verified artifact."""

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".download")
    with urlopen(MODEL_URL) as response, temporary.open("wb") as artifact:  # noqa: S310
        while chunk := response.read(1024 * 1024):
            artifact.write(chunk)
    actual = _sha256(temporary)
    if actual != MODEL_SHA256:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(f"checksum mismatch: expected {MODEL_SHA256}, got {actual}")
    temporary.replace(destination)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=DEFAULT_DESTINATION)
    args = parser.parse_args()
    destination = download_model(args.destination)
    print(f"verified model: {destination} ({destination.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
