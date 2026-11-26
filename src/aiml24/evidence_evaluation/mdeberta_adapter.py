"""Optional bridge to the separately recovered local mDeBERTa NLI baseline.

No checkpoint is downloaded here.  The external project and checkpoint are supplied only through
explicit local configuration, and the underlying adapter loads its CPU model once.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from aiml24.evidence_evaluation.nli import (
    NLIAdapter,
    NLIInferenceStatus,
    NLIRelation,
    NLIRequest,
    NLIResponse,
)


class ExternalMDebertaNLIAdapter:
    """Adapt the isolated M5 adapter without importing transformers into normal CI."""

    def __init__(self, project_root: Path, checkpoint_dir: Path) -> None:
        self._project_root = project_root
        self._checkpoint_dir = checkpoint_dir
        self._adapter: Any | None = None
        self._error: str | None = None

    def infer(self, request: NLIRequest) -> NLIResponse:
        adapter = self._load()
        if adapter is None:
            return NLIResponse(
                None,
                {},
                "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli",
                None,
                NLIInferenceStatus.UNAVAILABLE,
                self._error,
            )
        try:
            from aiml24_m5.contract import LanguageCode as ExternalLanguageCode  # type: ignore[import-not-found]
            from aiml24_m5.contract import NLIRequest as ExternalRequest

            response = adapter.infer(
                ExternalRequest(
                    request.original_claim,
                    request.exact_evidence_passage,
                    ExternalLanguageCode(request.claim_language.value),
                    ExternalLanguageCode(request.evidence_language.value),
                )
            )
            relation = (
                NLIRelation(response.relation.value) if response.relation is not None else None
            )
            scores = {NLIRelation(key.value): value for key, value in response.scores.items()}
            return NLIResponse(
                relation,
                scores,
                response.model_identifier,
                response.model_version,
                NLIInferenceStatus(response.status.value),
                response.error,
            )
        except Exception as error:
            return NLIResponse(
                None,
                {},
                "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli",
                None,
                NLIInferenceStatus.ERROR,
                f"NLI inference failed ({type(error).__name__}).",
            )

    def _load(self) -> Any | None:
        if self._adapter is not None or self._error is not None:
            return self._adapter
        if not self._project_root.is_dir() or not self._checkpoint_dir.is_dir():
            self._error = "Configured local NLI project or checkpoint is unavailable."
            return None
        try:
            sys.path.insert(0, str(self._project_root / "src"))
            from aiml24_m5.adapter import TransformersNLIAdapter  # type: ignore[import-not-found]

            self._adapter = TransformersNLIAdapter.load(
                checkpoint_dir=self._checkpoint_dir, local_files_only=True
            )
        except Exception as error:
            self._error = f"NLI adapter load failed ({type(error).__name__})."
        return self._adapter


def configured_mdeberta_adapter(
    project_root: str | None, checkpoint_dir: str | None
) -> NLIAdapter | None:
    if not project_root or not checkpoint_dir:
        return None
    return ExternalMDebertaNLIAdapter(Path(project_root), Path(checkpoint_dir))
