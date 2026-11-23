from pathlib import Path

from aiml24.retrieval.real_source import M3E2RealSourceProvider


def test_pending_or_missing_corpus_is_not_ready(tmp_path: Path) -> None:
    provider = M3E2RealSourceProvider(tmp_path / "missing.json")
    batch = provider.retrieve_candidates("student assistance")
    assert batch.corpus_ready is False
    assert batch.candidates == ()


def test_test_only_admitted_fixture_is_searchable() -> None:
    fixture = Path(__file__).parents[1] / "fixtures" / "m3_e2_test_only_admitted.json"
    batch = M3E2RealSourceProvider(fixture).retrieve_candidates("eligible student assistance")
    assert batch.corpus_ready is True
    assert batch.candidates[0].passage_id == "test-pib-001"
    assert batch.candidates[0].excerpt == batch.candidates[0].source.recorded_excerpt


def test_withdrawn_or_superseded_record_is_not_admitted(tmp_path: Path) -> None:
    source = (Path(__file__).parents[1] / "fixtures" / "m3_e2_test_only_admitted.json").read_text()
    tmp_path.joinpath("corpus.json").write_text(
        source.replace('"withdrawal_status": "active"', '"withdrawal_status": "withdrawn"')
    )
    assert (
        M3E2RealSourceProvider(tmp_path / "corpus.json").retrieve_candidates("student").corpus_ready
        is False
    )
