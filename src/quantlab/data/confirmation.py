"""Confirmation-only loader. Discovery views have no sealed dataset variant."""

from datetime import UTC, datetime
from pathlib import Path

from quantlab.data.records import Contract, Digest, Text
from quantlab.data.storage import canonical, publish_once, read_bounded, sha256


class Registration(Contract):
    hypotheses: tuple[Text, ...]
    configuration_sha256: Digest
    sealed_sha256: Digest
    thresholds: tuple[tuple[Text, float], ...]


def open_once(sealed: Path, ledger: Path, registration_id: str, configuration: bytes) -> bytes:
    """Consume a pre-existing registration before attempting any sealed read."""
    if len(registration_id) != 64 or any(c not in "0123456789abcdef" for c in registration_id):
        raise ValueError("invalid registration digest")
    data = read_bounded(ledger / "registrations" / registration_id)
    if sha256(data) != registration_id:
        raise ValueError("registration hash mismatch")
    registration = Registration.model_validate_json(data)
    names = sorted(set(registration.hypotheses))
    threshold_names = {name for name, _ in registration.thresholds}
    if not names or len(names) != len(registration.hypotheses) or threshold_names != set(names):
        raise ValueError("registration requires unique hypotheses and matching thresholds")
    if len(threshold_names) != len(registration.thresholds):
        raise ValueError("registration contains duplicated thresholds")
    if sha256(configuration) != registration.configuration_sha256:
        raise ValueError("configuration disagrees with the registration")
    key = sha256(canonical(names))
    receipt = canonical(
        {
            "registration": registration_id,
            "hypotheses": names,
            "attempted_at": datetime.now(UTC).isoformat(),
        }
    )
    try:
        publish_once(ledger / "access" / key, receipt)
    except FileExistsError:
        raise PermissionError("sealed access already consumed for this hypothesis set") from None
    payload = read_bounded(sealed / registration.sealed_sha256)
    if sha256(payload) != registration.sealed_sha256:
        raise ValueError("sealed object hash mismatch; access remains consumed")
    return payload
