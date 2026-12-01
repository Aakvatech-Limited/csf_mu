import hashlib
import json

import frappe
from frappe import _
from frappe.utils import now_datetime

from csf_mu.csf_mu.utils.mra_payload import build_mra_invoice_payload

# Seller and buyer come from Company and Customer, which can change after the invoice is sent.
MASTER_DATA_KEYS = ("seller", "buyer")


def get_request_hash(request_json):
	return hashlib.sha256((request_json or "").encode()).hexdigest()


def get_integrity_problems(log):
	"""Compare an accepted log with its stored hash and with the payload rebuilt from the invoice."""
	if get_request_hash(log.request_json) != log.request_hash:
		return [_("Stored MRA request does not match its hash.")]

	invoice = frappe.get_doc("Sales Invoice", log.sales_invoice)
	problems = []
	if invoice.docstatus != 1:
		problems.append(_("Sales Invoice is no longer submitted."))
	if (invoice.mra_uuid or "") != (log.mra_uuid or ""):
		problems.append(_("IRN on the Sales Invoice differs from the MRA log."))

	sent = next(
		(row for row in json.loads(log.request_json) if row.get("invoiceIdentifier") == invoice.name), {}
	)
	sent = _without_master_data(sent)
	rebuilt = _without_master_data(build_mra_invoice_payload(invoice, rebuild=True)[0])
	changed = sorted(key for key in sent.keys() | rebuilt.keys() if sent.get(key) != rebuilt.get(key))
	if changed:
		problems.append(_("Invoice data differs from what was sent to MRA: {0}").format(", ".join(changed)))
	return problems


def _without_master_data(payload):
	return {key: value for key, value in payload.items() if key not in MASTER_DATA_KEYS}


def verify_log(log_name):
	log = frappe.get_doc("MRA Einvoice Log", log_name)
	try:
		problems = get_integrity_problems(log)
	except Exception as exc:
		# A log that cannot be checked is reported as tampered, and the daily run goes on.
		frappe.log_error(
			title="MRA integrity check failed", reference_doctype="MRA Einvoice Log", reference_name=log_name
		)
		problems = [_("Integrity check failed: {0}").format(str(exc))]
	# db_set: an accepted log is read-only for users; only this check records its result.
	log.db_set(
		{
			"integrity_status": "Tampered" if problems else "Verified",
			"integrity_details": "\n".join(problems),
			"integrity_checked_on": now_datetime(),
		},
		update_modified=False,
	)
	return log.integrity_status


def verify_all_logs():
	"""Daily: verify every log that MRA accepted."""
	for log_name in frappe.get_all("MRA Einvoice Log", filters={"status": "SUCCESS"}, pluck="name"):
		verify_log(log_name)
