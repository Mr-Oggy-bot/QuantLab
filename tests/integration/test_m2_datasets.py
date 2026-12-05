"""Synthetic provider payloads, cache integrity, lineage and confirmation isolation."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pytest

from quantlab.data.confirmation import Registration, open_once
from quantlab.data.providers import (
    ALFRED_FIXTURE_TERMS,
    TREASURY_TERMS,
    AlfredVintageFixture,
    TreasuryCSV,
)
from quantlab.data.storage import DatasetStore, QualityPolicy, RawSnapshot, canonical, sha256

INGESTED = datetime(2021, 1, 10, tzinfo=UTC)


def receipt(source, terms, payload):
    return RawSnapshot(
        source=source,
        terms=terms,
        payload_sha256=sha256(payload),
        resource="synthetic-fixture.csv",
        retrieved_at=INGESTED,
    )


def test_treasury_snapshot_transform_and_cache_integrity(tmp_path):
    # Invented numbers in the provider's CSV shape.
    body = b"Date,1 Mo,10 Yr\n01/02/2020,,5.3\n01/03/2020,1.1,5.4\n"
    snapshot = receipt("us_treasury", TREASURY_TERMS, body)
    cache = DatasetStore(tmp_path)
    with ThreadPoolExecutor(max_workers=4) as executor:
        receipts = tuple(executor.map(lambda _: cache.put_raw(body, snapshot), range(8)))
    parent = receipts[0]
    assert set(receipts) == {parent}
    rows = TreasuryCSV().parse(*cache.read_raw(parent))
    assert rows[0].value is None
    publish = {
        "name": "synthetic_treasury",
        "partition": "synthetic_ground_truth",
        "transform": "treasury_csv@1",
        "raw_parents": (parent,),
    }
    version = cache.publish(**publish, rows=rows)
    assert cache.publish(**publish, rows=tuple(reversed(rows))) == version
    assert cache.read(version).manifest.quality.missing == (
        ("treasury_yield/daily_par_yield/1 Mo", 1),
    )
    index = cache.index(version)
    assert (
        index.at(datetime(2020, 1, 4, tzinfo=UTC)).history(
            "treasury_yield", "daily_par_yield", "10 Yr"
        )
        == ()
    )
    assert len(index.at(INGESTED).history("treasury_yield", "daily_par_yield", "10 Yr")) == 2
    with pytest.raises(ValueError, match="rejects missing"):
        cache.publish(**publish, rows=rows, policy=QualityPolicy(missing="reject"))
    with pytest.raises(ValueError, match="matching raw parent"):
        cache.publish(**{**publish, "raw_parents": ()}, rows=rows)
    with pytest.raises(ValueError, match="exclude queries"):
        RawSnapshot(
            source=snapshot.source,
            terms=snapshot.terms,
            payload_sha256=snapshot.payload_sha256,
            resource="https://example.invalid/data?credential=test",
            retrieved_at=INGESTED,
        )
    (tmp_path / "raw" / sha256(body)).write_bytes(b"tampered synthetic fixture")
    with pytest.raises(ValueError, match="hash mismatch"):
        cache.read(version)
    with pytest.raises(ValueError, match="immutable object failed verification"):
        cache.put_raw(body, snapshot)


def test_alfred_shape_vintage_changes_and_release_day_cutoff():
    observations = [
        {
            "date": "2020-06-01",
            "realtime_start": "2020-07-15",
            "realtime_end": "2020-08-14",
            "value": "10.1",
        },
        {
            "date": "2020-06-01",
            "realtime_start": "2020-08-15",
            "realtime_end": "2021-01-10",
            "value": "12.2",
        },
        {
            "date": "2020-09-01",
            "realtime_start": "2020-10-15",
            "realtime_end": "2021-01-10",
            "value": ".",
        },
    ]
    result = {"output_type": 1, "offset": 0, "count": 3, "observations": observations[::-1]}
    parser = AlfredVintageFixture("SYNTH", "index")
    body = canonical(result)
    snapshot = receipt("synthetic_alfred", ALFRED_FIXTURE_TERMS, body)
    rows = parser.parse(snapshot, body)
    assert [row.vintage for row in rows] == ["earliest_archived", "revised", "earliest_archived"]
    assert [row.value for row in rows] == [10.1, 12.2, None]
    assert rows[0].clock.availability == datetime(2020, 7, 16, 4, tzinfo=UTC)
    assert rows[0].clock.publication is None
    with pytest.raises(ValueError, match="size or digest"):
        parser.parse(snapshot, body + b" ")
    with pytest.raises(ValueError, match="unexpected provider"):
        parser.parse(receipt("alfred", "fred", body), body)
    incomplete = canonical({**result, "count": 4})
    with pytest.raises(ValueError, match="incomplete"):
        parser.parse(receipt("synthetic_alfred", ALFRED_FIXTURE_TERMS, incomplete), incomplete)

    gapped = [dict(item) for item in observations]
    gapped[0]["realtime_end"] = "2020-08-13"
    body = canonical({**result, "observations": gapped})
    with pytest.raises(ValueError, match="adjacent"):
        parser.parse(receipt("synthetic_alfred", ALFRED_FIXTURE_TERMS, body), body)

    truncated = [dict(item) for item in observations]
    truncated[1]["realtime_end"] = "2021-01-01"
    body = canonical({**result, "observations": truncated})
    with pytest.raises(ValueError, match="truncated"):
        parser.parse(receipt("synthetic_alfred", ALFRED_FIXTURE_TERMS, body), body)


def test_confirmation_claim_is_consumed_before_read_and_unavailable_to_dataset_store(tmp_path):
    data = b"dummy payload for testing the one-shot mechanism"
    config = b"fixture config"
    vault, ledger = tmp_path / "test-vault", tmp_path / "test-ledger"
    vault.mkdir()
    registrations = ledger / "registrations"
    registrations.mkdir(parents=True)
    registration = Registration(
        hypotheses=("test:A", "test:B"),
        configuration_sha256=sha256(config),
        sealed_sha256=sha256(data),
        thresholds=(("test:A", 0.05), ("test:B", 0.05)),
    )
    raw = canonical(registration.model_dump(mode="json"))
    identifier = sha256(raw)
    with pytest.raises(FileNotFoundError):
        open_once(vault, ledger, identifier, config)
    (registrations / identifier).write_bytes(raw)
    with pytest.raises(ValueError, match="configuration disagrees"):
        open_once(vault, ledger, identifier, b"changed")
    with pytest.raises(FileNotFoundError):
        open_once(vault, ledger, identifier, config)
    (vault / sha256(data)).write_bytes(data)
    with pytest.raises(PermissionError, match="already consumed"):
        open_once(vault, ledger, identifier, config)
    with pytest.raises(ValueError, match="macro_snapshot"):
        DatasetStore(tmp_path / "research").publish(
            name="dummy", partition="sealed_final", transform="example@1", rows=(), raw_parents=()
        )
