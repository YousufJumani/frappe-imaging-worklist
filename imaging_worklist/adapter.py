"""Server-side adapter for the three demo DocTypes in integration/site_test.py."""

from imaging_refs import InvalidReference, Source

from . import Acquisition, Evidence, Order, WorklistError, reconcile


def _read(frappe, doctype, name):
    if not isinstance(name, str) or not name.strip():
        raise WorklistError("Linked record unavailable.")
    try:
        record = frappe.get_doc(doctype, name)
        record.check_permission("read")
    except (frappe.DoesNotExistError, frappe.PermissionError):
        raise WorklistError("Linked record unavailable.") from None
    if record.docstatus != 1:
        raise WorklistError("Submit linked records first.")
    return record


def before_submit(doc, method=None):
    import frappe

    try:
        req = _read(frappe, "Demo Imaging Order", doc.work_order)
        src = _read(frappe, "Demo Acquisition", doc.acquisition)
        order = Order(req.ticket, req.modality, req.study_uid)
        source = Source(
            src.study_uid, src.series_uid, src.instance_uid, src.frame_count
        )
        acquired = Acquisition(src.ticket, src.modality, source)
        doc.review_queue = reconcile(
            order,
            acquired,
            Evidence(doc.series_uid, doc.instance_uid, doc.frame_number),
        )
    except (WorklistError, InvalidReference) as exc:
        frappe.throw(frappe._(str(exc)))
