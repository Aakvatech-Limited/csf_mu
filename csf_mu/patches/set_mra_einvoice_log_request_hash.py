import json

import frappe

from csf_mu.csf_mu.utils.mra_integrity import get_request_hash


def execute():
	"""Backfill logs and invoices sent before request_hash and mra_previous_note_hash were stored."""
	for log in frappe.get_all(
		"MRA Einvoice Log", filters={"request_hash": ("is", "not set")}, fields=["name", "request_json"]
	):
		frappe.db.set_value(
			"MRA Einvoice Log",
			log.name,
			"request_hash",
			get_request_hash(log.request_json),
			update_modified=False,
		)
		set_sent_previous_note_hash(log.request_json)


def set_sent_previous_note_hash(request_json):
	for row in json.loads(request_json or "[]"):
		name = row.get("invoiceIdentifier")
		if name and not frappe.db.get_value("Sales Invoice", name, "mra_previous_note_hash"):
			frappe.db.set_value(
				"Sales Invoice",
				name,
				"mra_previous_note_hash",
				row.get("previousNoteHash"),
				update_modified=False,
			)
