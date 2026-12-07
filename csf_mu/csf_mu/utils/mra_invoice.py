import json
from uuid import uuid4

import frappe
import requests
from frappe import _
from frappe.query_builder.functions import Coalesce
from frappe.utils import cint, now_datetime

from csf_mu.csf_mu.doctype.ebs_setting.ebs_setting import get_company_mra_settings
from csf_mu.csf_mu.utils.mra_api import sign_payload, transmit_invoice
from csf_mu.csf_mu.utils.mra_integrity import get_request_hash
from csf_mu.csf_mu.utils.mra_payload import _compute_previous_note_hash, build_mra_invoice_payload


def _reset_or_create_log(doc, payload_json, allow_existing_log=True):
	existing = frappe.db.exists("MRA Einvoice Log", {"sales_invoice": doc.name})
	if existing and not allow_existing_log:
		return None

	if existing:
		log = frappe.get_doc("MRA Einvoice Log", existing)
		log.status = "PENDING"
		log.error_summary = ""
		log.request_json = payload_json
		log.request_hash = get_request_hash(payload_json)
		log.response_json = ""
		log.request_id = ""
		log.request_datetime = ""
		log.response_id = ""
		log.response_datetime = ""
		log.mra_uuid = ""
		log.mra_qr_code = ""
		log.save(ignore_permissions=True)
	else:
		log = frappe.new_doc("MRA Einvoice Log")
		log.sales_invoice = doc.name
		log.company = doc.company
		log.status = "PENDING"
		log.invoice_identifier = doc.name
		log.request_json = payload_json
		log.request_hash = get_request_hash(payload_json)
		log.insert(ignore_permissions=True)

	doc.db_set("mra_status", "PENDING", update_modified=False)
	return log


def _send_invoice_to_mra(doc, allow_existing_log=False):
	settings_detail = get_company_mra_settings(doc.company, throw=False)
	if not settings_detail or not settings_detail.public_key_certificate:
		log = _reset_or_create_log(doc, "[]", allow_existing_log=allow_existing_log)
		if not log:
			return
		log.status = "ERRORS"
		log.error_summary = f"EBS Setting with Public Key Certificate is required for company {doc.company}."
		log.save(ignore_permissions=True)
		doc.db_set("mra_status", "ERRORS", update_modified=False)
		return

	payload_list = build_mra_invoice_payload(doc)
	payload_json = json.dumps(payload_list)

	log = _reset_or_create_log(doc, payload_json, allow_existing_log=allow_existing_log)
	if not log:
		return

	try:
		signed_hash = sign_payload(payload_json, settings_detail)
		request_payload, response = transmit_invoice(
			payload_json,
			signed_hash,
			company=doc.company,
			settings_detail=settings_detail,
		)
	except requests.RequestException as exc:
		# Connection or timeout: stay PENDING so send_pending_invoices retries it.
		log.error_summary = f"MRA not reachable, will retry: {exc}"
		log.save(ignore_permissions=True)
		return
	except Exception as exc:
		log.status = "ERRORS"
		log.error_summary = str(exc)
		log.save(ignore_permissions=True)
		doc.db_set("mra_status", "ERRORS", update_modified=False)
		return

	log.request_id = request_payload.get("requestId")
	log.request_datetime = request_payload.get("requestDateTime")
	log.response_id = response.get("responseId")
	log.response_datetime = response.get("responseDateTime")
	log.status = response.get("status") or "ERROR"
	log.response_json = json.dumps(response)

	irn = None
	qr_code = None
	errors = []
	for inv in response.get("fiscalisedInvoices") or []:
		if inv.get("invoiceIdentifier") == doc.name:
			irn = inv.get("irn") or inv.get("uuid")
			qr_code = inv.get("qrCode")
			errors = inv.get("errorMessages") or []
			break

	if irn:
		log.mra_uuid = irn
		doc.db_set("mra_uuid", irn, update_modified=False)

	if qr_code:
		log.mra_qr_code = qr_code
		doc.db_set("mra_qr_code", qr_code, update_modified=False)

	if errors:
		log.error_summary = json.dumps(errors)
	elif (response.get("status") or "").upper() in ("ERROR", "ERRORS", "HAS_ERRORS"):
		log.error_summary = json.dumps(response.get("errorMessages") or [])

	log.save(ignore_permissions=True)
	doc.db_set("mra_status", log.status, update_modified=False)


def create_invoice_log(doc, method=None):
	# MRA requirement 10: the issue date is the server submit time, which users cannot change.
	# Recorded even while EBS Setting is disabled, so invoices sent later keep their real time.
	if frappe.db.exists("EBS Setting", doc.company):
		doc.db_set("mra_issued_on", now_datetime(), update_modified=False)
	settings_detail = get_company_mra_settings(doc.company, throw=False)
	if not settings_detail:
		return
	if not cint(settings_detail.auto_send_to_mra_on_submit):
		return
	# Send after commit so submit never waits on MRA; the scheduler retries if this fails.
	doc.db_set("mra_status", "PENDING", update_modified=False)
	frappe.enqueue(
		"csf_mu.csf_mu.utils.mra_invoice.send_invoice_job",
		queue="short",
		enqueue_after_commit=True,
		sales_invoice=doc.name,
	)


def send_invoice_job(sales_invoice):
	send_queued_invoice(sales_invoice)


def send_pending_invoices():
	"""Scheduled: send PENDING invoices per company in counter order; stop a company at a connection failure."""
	for setting in frappe.get_all(
		"EBS Setting",
		filters={"auto_send_to_mra_on_submit": 1},
		fields=["company", "max_invoices_per_request"],
	):
		for name in get_pending_invoices(setting.company, setting.max_invoices_per_request or 500):
			status = send_queued_invoice(name)
			# Keep each MRA result even if a later invoice fails.
			frappe.db.commit()  # nosemgrep
			if status == "PENDING":
				break


def get_pending_invoices(company, limit):
	invoice = frappe.qb.DocType("Sales Invoice")
	return (
		frappe.qb.from_(invoice)
		.select(invoice.name)
		.where((invoice.docstatus == 1) & (invoice.company == company) & (invoice.mra_status == "PENDING"))
		# Unsent invoices have counter 0; send them after the ones that already have a counter.
		.orderby(Coalesce(invoice.mra_invoice_counter, 0) == 0)
		.orderby(invoice.mra_invoice_counter)
		.orderby(invoice.creation)
		.limit(limit)
	).run(pluck=True)


def send_queued_invoice(sales_invoice):
	"""Send one invoice once: lock the EBS Setting row, re-read the status, skip if already accepted."""
	company = frappe.db.get_value("Sales Invoice", sales_invoice, "company")
	get_company_mra_settings(company, for_update=True)
	status = frappe.db.get_value("Sales Invoice", sales_invoice, "mra_status", for_update=True)
	if (status or "").upper() == "SUCCESS":
		return status
	_send_batch_invoice(frappe.get_doc("Sales Invoice", sales_invoice))
	return frappe.db.get_value("Sales Invoice", sales_invoice, "mra_status")


def before_cancel_invoice(doc, method=None):
	"""Block cancel once MRA has fiscalised the invoice; corrections go through CRN or DRN."""
	if doc.get("mra_uuid") or (doc.get("mra_status") or "").upper() == "SUCCESS":
		frappe.throw(
			_(
				"Cannot cancel Sales Invoice {0} because MRA has fiscalised it. Raise a credit note or debit note instead."
			).format(doc.name),
			title=_("Fiscalised by MRA"),
		)


@frappe.whitelist(methods=["POST"])
def resend_invoice_to_mra(sales_invoice):
	doc = frappe.get_doc("Sales Invoice", sales_invoice)
	if doc.docstatus != 1:
		frappe.throw("Only submitted Sales Invoices can be re-sent to MRA.")
	status = (doc.get("mra_status") or "").upper()
	if status not in ("ERROR", "ERRORS"):
		frappe.throw("Re-send is allowed only for invoices with status ERROR or ERRORS.")
	get_company_mra_settings(doc.company)
	_send_invoice_to_mra(doc, allow_existing_log=True)
	return {"status": doc.get("mra_status")}


@frappe.whitelist()
def get_prf_trn_setting(company=None):
	if not company:
		return 0
	settings_detail = get_company_mra_settings(company, throw=False)
	return (settings_detail.enable_prf_trn if settings_detail else 0) or 0


@frappe.whitelist(methods=["POST"])
def batch_transmit_invoices(sales_invoices):
	if isinstance(sales_invoices, str):
		try:
			sales_invoices = json.loads(sales_invoices)
		except Exception:
			sales_invoices = [s.strip() for s in sales_invoices.splitlines() if s.strip()]

	if not sales_invoices:
		frappe.throw("Select one or more Sales Invoices for batch transmit.")

	eligible_docs = []
	skipped = []
	companies = set()
	for name in sales_invoices:
		doc = frappe.get_doc("Sales Invoice", name)
		if doc.docstatus != 1:
			frappe.throw(f"Sales Invoice {name} must be submitted before sending to MRA.")
		status = (doc.get("mra_status") or "").upper()
		if status == "SUCCESS":
			skipped.append(name)
			continue
		eligible_docs.append(doc)
		companies.add(doc.company)

	if not eligible_docs:
		frappe.throw("All selected invoices are already SUCCESS.")

	if len(companies) > 1:
		frappe.throw("Batch transmit currently supports one company per request.")

	company = eligible_docs[0].company
	get_company_mra_settings(company)

	task_id = uuid4().hex
	frappe.enqueue(
		"csf_mu.csf_mu.utils.mra_invoice.batch_transmit_job",
		queue="long",
		sales_invoices=[doc.name for doc in eligible_docs],
		company=company,
		task_id=task_id,
	)
	frappe.local.response["task_id"] = task_id
	return {"queued": len(eligible_docs), "skipped": skipped}


def batch_transmit_job(sales_invoices, company=None, task_id=None):
	"""Send all selected invoices in one MRA request; each invoice chains to the one before it."""
	title = "MRA Batch Transmit"
	frappe.publish_progress(0, title=title, description="Preparing invoices...", task_id=task_id)

	docs = [frappe.get_doc("Sales Invoice", name) for name in sales_invoices]
	docs = [doc for doc in docs if not company or doc.company == company]
	if not docs:
		frappe.publish_progress(100, title=title, description="No invoices to process.", task_id=task_id)
		return

	settings_detail = get_company_mra_settings(docs[0].company, throw=False)
	if not settings_detail or not settings_detail.public_key_certificate:
		for doc in docs:
			_send_invoice_to_mra(doc, allow_existing_log=True)
		frappe.publish_progress(100, title=title, description="Failed.", task_id=task_id)
		return

	payload_list, docs = get_batch_payload(docs)
	if not docs:
		frappe.publish_progress(100, title=title, description="Failed.", task_id=task_id)
		return

	payload_json = json.dumps(payload_list)
	logs = {doc.name: _reset_or_create_log(doc, payload_json, allow_existing_log=True) for doc in docs}
	try:
		signed_hash = sign_payload(payload_json, settings_detail)
		request_payload, response = transmit_invoice(
			payload_json, signed_hash, company=docs[0].company, settings_detail=settings_detail
		)
	except requests.RequestException as exc:
		# Connection or timeout: stay PENDING so send_pending_invoices retries each invoice.
		for doc in docs:
			logs[doc.name].error_summary = f"MRA not reachable, will retry: {exc}"
			logs[doc.name].save(ignore_permissions=True)
		frappe.publish_progress(100, title=title, description="Failed.", task_id=task_id)
		return
	except Exception as exc:
		for doc in docs:
			set_batch_log_error(doc, logs[doc.name], str(exc))
		frappe.publish_progress(100, title=title, description="Failed.", task_id=task_id)
		return

	for doc in docs:
		save_batch_response(doc, logs[doc.name], request_payload, response)
	frappe.publish_progress(100, title=title, description="Completed.", task_id=task_id)


def get_batch_payload(docs):
	"""Return the payload list and the invoices in it; an invoice that fails to build gets an error log."""
	payload_list = []
	built_docs = []
	last_doc_by_type = {}
	for doc in docs:
		frappe.db.savepoint("mra_batch_invoice")
		try:
			invoice = build_mra_invoice_payload(doc)[0]
		except Exception as exc:
			frappe.db.rollback(save_point="mra_batch_invoice")
			frappe.log_error(
				title="MRA batch payload failed", reference_doctype="Sales Invoice", reference_name=doc.name
			)
			set_batch_log_error(doc, _reset_or_create_log(doc, "[]", allow_existing_log=True), str(exc))
			continue
		invoice_type = invoice["invoiceTypeDesc"]
		previous_doc = last_doc_by_type.get(invoice_type)
		if previous_doc:
			invoice["previousNoteHash"] = _compute_previous_note_hash(previous_doc, invoice_type)
			doc.db_set("mra_previous_note_hash", invoice["previousNoteHash"], update_modified=False)
		last_doc_by_type[invoice_type] = doc
		payload_list.append(invoice)
		built_docs.append(doc)
	return payload_list, built_docs


def set_batch_log_error(doc, log, error_summary):
	log.status = "ERRORS"
	log.error_summary = error_summary
	log.save(ignore_permissions=True)
	doc.db_set("mra_status", "ERRORS", update_modified=False)


def save_batch_response(doc, log, request_payload, response):
	log.request_id = request_payload.get("requestId")
	log.request_datetime = request_payload.get("requestDateTime")
	log.response_id = response.get("responseId")
	log.response_datetime = response.get("responseDateTime")
	log.response_json = json.dumps(response)

	invoice_response = next(
		(inv for inv in response.get("fiscalisedInvoices") or [] if inv.get("invoiceIdentifier") == doc.name),
		None,
	)
	if not invoice_response:
		set_batch_log_error(doc, log, "No response for invoice in batch transmit.")
		return

	log.status = invoice_response.get("status") or response.get("status") or "ERROR"
	irn = invoice_response.get("irn") or invoice_response.get("uuid")
	qr_code = invoice_response.get("qrCode")
	errors = invoice_response.get("errorMessages") or []
	log.mra_uuid = irn or ""
	log.mra_qr_code = qr_code or ""
	if irn:
		doc.db_set("mra_uuid", irn, update_modified=False)
	if qr_code:
		doc.db_set("mra_qr_code", qr_code, update_modified=False)
	if not errors and log.status.upper() in ("ERROR", "ERRORS", "HAS_ERRORS"):
		errors = response.get("errorMessages") or []
	log.error_summary = json.dumps(errors) if errors else ""
	log.save(ignore_permissions=True)
	doc.db_set("mra_status", log.status, update_modified=False)


def _send_batch_invoice(doc):
	"""Send one batch invoice; record a build or send error on its log so the batch continues."""
	frappe.db.savepoint("mra_batch_invoice")
	try:
		_send_invoice_to_mra(doc, allow_existing_log=True)
	except Exception as exc:
		frappe.db.rollback(save_point="mra_batch_invoice")
		frappe.log_error(
			title="MRA batch transmit failed", reference_doctype="Sales Invoice", reference_name=doc.name
		)
		log = _reset_or_create_log(doc, "[]", allow_existing_log=True)
		log.status = "ERRORS"
		log.error_summary = str(exc)
		log.save(ignore_permissions=True)
		doc.db_set("mra_status", "ERRORS", update_modified=False)
