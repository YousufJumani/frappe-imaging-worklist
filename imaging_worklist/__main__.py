"""Run an offline reconciliation without files, images or a database."""

from dataclasses import replace

from . import Acquisition, Evidence, Order, WorklistError, reconcile


def metadata():
    return {
        "00080050": {"vr": "SH", "Value": ["DEMO-0001"]},
        "00080060": {"vr": "CS", "Value": ["CT"]},
        "0020000D": {"vr": "UI", "Value": ["2.25.101"]},
        "0020000E": {"vr": "UI", "Value": ["2.25.102"]},
        "00080018": {"vr": "UI", "Value": ["2.25.103"]},
        "00280008": {"vr": "IS", "Value": ["12"]},
    }


def demo():
    return (
        Order("DEMO-0001", "CT", "2.25.101"),
        Acquisition.from_metadata(metadata()),
        Evidence("2.25.102", "2.25.103", 12),
    )


if __name__ == "__main__":
    order, acquisition, reference = demo()
    for candidate, evidence in [
        (order, reference),
        (replace(order, modality="MR"), reference),
        (order, replace(reference, frame=13)),
    ]:
        try:
            print(reconcile(candidate, acquisition, evidence))
        except WorklistError as error:
            print("Hold:", error)
