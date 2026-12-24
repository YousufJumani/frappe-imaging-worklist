"""Reconcile synthetic work orders against independent image metadata."""

import re
from dataclasses import dataclass

from imaging_refs import InvalidReference, Source, check
from imaging_refs.dicom_json import from_dicom_json

__version__ = "0.1.0"


class WorklistError(ValueError):
    """Provide a stable reason without displaying supplied values."""


def _validate(ticket, modality, study):
    if not isinstance(ticket, str) or not re.fullmatch(r"DEMO-[0-9]{4}", ticket):
        raise WorklistError("Invalid demo ticket.")
    if modality not in ("CT", "MR", "US"):
        raise WorklistError("Unknown demo modality.")
    if not isinstance(study, str) or not re.fullmatch(r"2\.25\.[1-9][0-9]{0,8}", study):
        raise WorklistError("Invalid demo study.")


@dataclass(frozen=True)
class Order:
    ticket: str
    modality: str
    study_uid: str

    def __post_init__(self):
        _validate(self.ticket, self.modality, self.study_uid)


@dataclass(frozen=True)
class Acquisition:
    ticket: str
    modality: str
    source: Source

    def __post_init__(self):
        _validate(self.ticket, self.modality, self.source.study_uid)

    @classmethod
    def from_metadata(cls, metadata):
        """Read accession number, modality and the four fields used by Imaging Refs."""

        def one(tag, vr):
            item = metadata.get(tag)
            if (
                isinstance(item, dict)
                and set(item) == {"vr", "Value"}
                and item["vr"] == vr
            ):
                values = item["Value"]
                if (
                    isinstance(values, list)
                    and len(values) == 1
                    and isinstance(values[0], str)
                ):
                    return values[0]
            raise WorklistError("Invalid accession or modality.")

        try:
            source = from_dicom_json(metadata)
        except InvalidReference:
            raise WorklistError("Invalid reference metadata.") from None
        return cls(one("00080050", "SH"), one("00080060", "CS"), source)


@dataclass(frozen=True)
class Evidence:
    series_uid: str
    instance_uid: str
    frame: int


def reconcile(order: Order, acquired: Acquisition, evidence: Evidence) -> str:
    """Return a review queue. Never generate a transaction or interpret pixels."""
    if order.ticket != acquired.ticket:
        raise WorklistError("Accession mismatch.")
    if order.modality != acquired.modality:
        raise WorklistError("Modality mismatch.")
    try:
        check(
            acquired.source,
            study_uid=order.study_uid,
            series_uid=evidence.series_uid,
            instance_uid=evidence.instance_uid,
            frame=evidence.frame,
        )
    except InvalidReference as exc:
        raise WorklistError(str(exc)) from None
    return "Ready for review"
