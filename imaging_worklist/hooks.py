app_name = "imaging_worklist"
app_title = "Imaging Worklist"
app_publisher = "Kamyar Naderi"
app_description = "Verify synthetic order and imaging evidence before handoff"
app_license = "MIT"
doc_events = {
    "Demo Imaging Handoff": {"before_submit": "imaging_worklist.adapter.before_submit"}
}
