"""Install demo schema only on a fresh synthetic.localhost site."""

import frappe

from imaging_worklist.__main__ import demo
from imaging_worklist.adapter import before_submit


def create_type(name, specs):
    fields = [
        {
            "fieldname": key,
            "label": key.replace("_", " ").title(),
            "fieldtype": kind,
            "options": options,
            "reqd": int(key != "review_queue"),
            "read_only": int(key == "review_queue"),
            "unique": int(
                key == "work_order"
                or (name == "Demo Imaging Order" and key == "ticket")
            ),
        }
        for key, kind, options in specs
    ]
    frappe.get_doc(
        {
            "doctype": "DocType",
            "name": name,
            "module": "Custom",
            "custom": 1,
            "is_submittable": 1,
            "fields": fields,
            "permissions": [
                {
                    "role": "System Manager",
                    "read": 1,
                    "write": 1,
                    "create": 1,
                    "submit": 1,
                }
            ],
        }
    ).insert()


def install_schema():
    common = [(key, "Data", None) for key in ("ticket", "modality", "study_uid")]
    ids = [("series_uid", "Data", None), ("instance_uid", "Data", None)]
    create_type("Demo Imaging Order", common)
    create_type("Demo Acquisition", common + ids + [("frame_count", "Int", None)])
    create_type(
        "Demo Imaging Handoff",
        [
            ("work_order", "Link", "Demo Imaging Order"),
            ("acquisition", "Link", "Demo Acquisition"),
            *ids,
            ("frame_number", "Int", None),
            ("review_queue", "Data", None),
        ],
    )


def exercise():
    install_schema()
    request, acquired, ref = demo()
    order = frappe.get_doc({"doctype": "Demo Imaging Order", **vars(request)}).insert()
    order.submit()
    source = frappe.get_doc(
        {
            "doctype": "Demo Acquisition",
            "ticket": acquired.ticket,
            "modality": acquired.modality,
            **vars(acquired.source),
        }
    ).insert()
    source.submit()
    frappe.db.commit()

    def handoff(frame):
        return frappe.get_doc(
            {
                "doctype": "Demo Imaging Handoff",
                "work_order": order.name,
                "acquisition": source.name,
                "series_uid": ref.series_uid,
                "instance_uid": ref.instance_uid,
                "frame_number": frame,
            }
        )

    bad = handoff(13).insert()
    try:
        bad.submit()
    except frappe.ValidationError as exc:
        if "Frame exceeds" not in str(exc):
            raise
        frappe.db.rollback()
    else:
        raise AssertionError("Out-of-range frame accepted")
    valid = handoff(12).insert()
    frappe.set_user("Guest")
    try:
        before_submit(valid)
    except frappe.ValidationError as exc:
        if "Linked record unavailable" not in str(exc):
            raise
    else:
        raise AssertionError("Guest could read linked records")
    finally:
        frappe.set_user("Administrator")
    valid.submit()
    valid.reload()
    assert valid.docstatus == 1 and valid.review_queue == "Ready for review"
    try:
        handoff(1).insert()
    except frappe.UniqueValidationError:
        pass
    else:
        raise AssertionError("Two handoffs accepted for one order")
    print(
        "PASS: frame bound, Guest access, persisted queue and duplicate order constraint"
    )


if __name__ == "__main__":
    frappe.init(site="synthetic.localhost")
    try:
        frappe.connect()
        exercise()
    finally:
        frappe.destroy()
