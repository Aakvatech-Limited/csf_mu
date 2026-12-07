import base64
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import frappe
import requests
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, get_datetime, now_datetime
from frappe.utils.password import set_encrypted_password

from csf_mu.csf_mu.report.mra_integration_monitor.mra_integration_monitor import get_report_summary
from csf_mu.csf_mu.utils.mra_integrity import get_request_hash, verify_all_logs, verify_log
from csf_mu.csf_mu.utils.mra_invoice import (
	_reset_or_create_log,
	_send_batch_invoice,
	batch_transmit_job,
	before_cancel_invoice,
	create_invoice_log,
	get_pending_invoices,
	send_queued_invoice,
)
from csf_mu.csf_mu.utils.mra_payload import (
	_compute_previous_note_hash,
	_get_invoice_counter,
	build_mra_invoice_payload,
	get_previous_note_hash,
)


def make_sales_invoice(**fields):
	return frappe.get_doc({"doctype": "Sales Invoice", "name": "ACC-SINV-MRA-TEST", **fields})


class TestBeforeCancelInvoice(IntegrationTestCase):
	def test_hook_is_registered(self):
		hooks = frappe.get_hooks("doc_events")["Sales Invoice"]["before_cancel"]
		self.assertIn("csf_mu.csf_mu.utils.mra_invoice.before_cancel_invoice", hooks)

	def test_success_status_blocks_cancel(self):
		with self.assertRaisesRegex(frappe.ValidationError, "credit note or debit note"):
			before_cancel_invoice(make_sales_invoice(mra_status="SUCCESS"))

	def test_irn_blocks_cancel(self):
		with self.assertRaises(frappe.ValidationError):
			before_cancel_invoice(make_sales_invoice(mra_status="ERRORS", mra_uuid="IRN-123"))

	def test_errors_status_allows_cancel(self):
		before_cancel_invoice(make_sales_invoice(mra_status="ERRORS"))

	def test_unsent_invoice_allows_cancel(self):
		before_cancel_invoice(make_sales_invoice())


class MRAInvoiceTestCase(IntegrationTestCase):
	"""Fresh company and EBS Setting, with helpers to insert and send invoices."""

	def setUp(self):
		used = frappe.get_all(
			"Sales Invoice", filters={"mra_invoice_counter": (">", 0)}, pluck="company", distinct=True
		)
		self.company = frappe.get_all("Company", filters={"name": ("not in", used or [""])}, pluck="name")[0]
		frappe.db.delete("EBS Setting", {"company": self.company})
		setting = frappe.get_doc(
			{"doctype": "EBS Setting", "company": self.company, "mra_invoice_counter": 0}
		)
		setting.flags.ignore_links = setting.flags.ignore_mandatory = True
		setting.insert(ignore_permissions=True)
		self.clock = 0

	def tearDown(self):
		frappe.db.rollback()

	def insert_invoice(self, name, posting_date="2026-11-01"):
		frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"name": name,
				"company": self.company,
				"docstatus": 1,
				"posting_date": posting_date,
				"posting_time": "10:00:00",
				"grand_total": 100,
				"mra_invoice_type_desc": "STD",
			}
		).db_insert()
		return frappe.get_doc("Sales Invoice", name)

	def send(self, name, mra_status="SUCCESS"):
		"""Run the counter and hash steps of a send, then record the MRA result in its log."""
		doc = frappe.get_doc("Sales Invoice", name)
		_get_invoice_counter(doc)
		prev_hash = get_previous_note_hash(doc, "STD")
		doc.db_set("mra_status", mra_status)
		self.clock += 1
		frappe.db.delete("MRA Einvoice Log", {"sales_invoice": name})
		frappe.get_doc(
			{
				"doctype": "MRA Einvoice Log",
				"name": f"LOG-{name}",
				"sales_invoice": name,
				"company": self.company,
				"status": mra_status,
				"modified": add_to_date("2026-11-01 00:00:00", seconds=self.clock),
			}
		).db_insert()
		return prev_hash

	def counter_of(self, name):
		return frappe.db.get_value("Sales Invoice", name, "mra_invoice_counter")

	def hash_of(self, name):
		return _compute_previous_note_hash(frappe.get_doc("Sales Invoice", name), "STD")

	def stored_hash(self, name):
		return frappe.db.get_value("Sales Invoice", name, "mra_previous_note_hash")


class TestPreviousNoteHash(MRAInvoiceTestCase):
	"""Chain links each send to the invoice MRA accepted most recently; counters never change."""

	def test_first_invoice_sends_and_stores_zero(self):
		self.insert_invoice("MRA-HASH-1")
		self.assertEqual(self.send("MRA-HASH-1"), "0")
		self.assertEqual(self.stored_hash("MRA-HASH-1"), "0")

	def test_batch_of_three_chains_in_send_order(self):
		for i in (1, 2, 3):
			self.insert_invoice(f"MRA-HASH-{i}")
		hashes = [self.send(f"MRA-HASH-{i}") for i in (1, 2, 3)]
		self.assertEqual(hashes, ["0", self.hash_of("MRA-HASH-1"), self.hash_of("MRA-HASH-2")])
		self.assertEqual(self.stored_hash("MRA-HASH-3"), self.hash_of("MRA-HASH-2"))

	def test_failed_invoice_is_skipped_by_chain(self):
		for i in (1, 2, 3):
			self.insert_invoice(f"MRA-HASH-{i}")
		self.send("MRA-HASH-1")
		self.send("MRA-HASH-2", mra_status="ERRORS")
		self.assertEqual(self.send("MRA-HASH-3"), self.hash_of("MRA-HASH-1"))

	def test_resend_keeps_counter_and_links_to_latest_accepted(self):
		for i in (1, 2, 3):
			self.insert_invoice(f"MRA-HASH-{i}")
		self.send("MRA-HASH-1")
		self.send("MRA-HASH-2", mra_status="ERRORS")
		self.send("MRA-HASH-3")
		counter = self.counter_of("MRA-HASH-2")
		self.assertEqual(self.send("MRA-HASH-2"), self.hash_of("MRA-HASH-3"))
		self.assertEqual(self.counter_of("MRA-HASH-2"), counter)

	def test_counters_follow_generation_order(self):
		for i in (1, 2, 3):
			self.insert_invoice(f"MRA-HASH-{i}")
			self.send(f"MRA-HASH-{i}", mra_status="ERRORS")
		counters = [self.counter_of(f"MRA-HASH-{i}") for i in (1, 2, 3)]
		self.assertEqual(counters, [counters[0], counters[0] + 1, counters[0] + 2])

	def test_cancelled_failed_invoice_does_not_break_chain(self):
		for i in (1, 2, 3):
			self.insert_invoice(f"MRA-HASH-{i}")
		self.send("MRA-HASH-1")
		self.send("MRA-HASH-2", mra_status="ERRORS")
		frappe.db.set_value("Sales Invoice", "MRA-HASH-2", "docstatus", 2)
		self.assertEqual(self.send("MRA-HASH-3"), self.hash_of("MRA-HASH-1"))

	def test_back_dated_invoice_follows_acceptance_not_posting_date(self):
		self.insert_invoice("MRA-HASH-1", posting_date="2026-11-10")
		self.insert_invoice("MRA-HASH-2", posting_date="2026-10-01")
		self.insert_invoice("MRA-HASH-3", posting_date="2026-11-05")
		for i in (1, 2):
			self.send(f"MRA-HASH-{i}")
		self.assertEqual(self.send("MRA-HASH-3"), self.hash_of("MRA-HASH-2"))

	def test_batch_records_build_error_and_continues(self):
		frappe.db.set_value(
			"EBS Setting", {"company": self.company}, "public_key_certificate", "/private/files/test-mra.crt"
		)
		doc = self.insert_invoice("MRA-HASH-1")
		doc.db_set("is_return", 1)
		_send_batch_invoice(frappe.get_doc("Sales Invoice", "MRA-HASH-1"))
		log = frappe.get_doc("MRA Einvoice Log", {"sales_invoice": "MRA-HASH-1"})
		self.assertEqual(log.status, "ERRORS")
		self.assertIn("Return Against", log.error_summary)
		self.assertEqual(frappe.db.get_value("Sales Invoice", "MRA-HASH-1", "mra_status"), "ERRORS")


class TestBatchTransmit(MRAInvoiceTestCase):
	"""List view batch sends all selected invoices in one MRA request, chained in order."""

	def setUp(self):
		super().setUp()
		frappe.db.set_value(
			"EBS Setting", {"company": self.company}, "public_key_certificate", "/private/files/test-mra.crt"
		)
		self.names = [f"MRA-BATCH-{i}" for i in (1, 2, 3)]
		for name in self.names:
			self.insert_invoice(name)
		self.sent_payloads = []
		self.broken = set()

	def build_payload(self, doc):
		if doc.name in self.broken:
			frappe.throw("Return Against is required for Credit/Debit Notes (CRN/DRN).")
		return [{"invoiceIdentifier": doc.name, "invoiceTypeDesc": "STD", "previousNoteHash": "0"}]

	def transmit(self, response):
		def fake_transmit(payload_json, signed_hash, company=None, settings_detail=None):
			self.sent_payloads.append(json.loads(payload_json))
			return {"requestId": "REQ-1", "requestDateTime": "20261201 10:00:00"}, response

		return fake_transmit

	def run_batch(self, response, transmit=None):
		with (
			patch("csf_mu.csf_mu.utils.mra_invoice.build_mra_invoice_payload", self.build_payload),
			patch("csf_mu.csf_mu.utils.mra_invoice.sign_payload", return_value="SIGNED"),
			patch("csf_mu.csf_mu.utils.mra_invoice.transmit_invoice", transmit or self.transmit(response)),
		):
			batch_transmit_job(self.names, company=self.company)

	def accepted_response(self):
		invoices = [
			{"invoiceIdentifier": name, "status": "SUCCESS", "irn": f"IRN-{name}"} for name in self.names
		]
		return {"responseId": "RESP-1", "status": "SUCCESS", "fiscalisedInvoices": invoices}

	def test_all_invoices_go_in_one_request(self):
		self.run_batch(self.accepted_response())
		self.assertEqual(len(self.sent_payloads), 1)
		self.assertEqual([inv["invoiceIdentifier"] for inv in self.sent_payloads[0]], self.names)

	def test_each_invoice_chains_to_the_one_before_it(self):
		self.run_batch(self.accepted_response())
		hashes = [inv["previousNoteHash"] for inv in self.sent_payloads[0]]
		self.assertEqual(hashes, ["0", self.hash_of("MRA-BATCH-1"), self.hash_of("MRA-BATCH-2")])
		self.assertEqual(self.stored_hash("MRA-BATCH-3"), self.hash_of("MRA-BATCH-2"))

	def test_each_log_stores_the_shared_request_and_its_own_irn(self):
		self.run_batch(self.accepted_response())
		for name in self.names:
			log = frappe.get_doc("MRA Einvoice Log", {"sales_invoice": name})
			self.assertEqual((log.status, log.request_id, log.mra_uuid), ("SUCCESS", "REQ-1", f"IRN-{name}"))
			self.assertEqual(frappe.db.get_value("Sales Invoice", name, "mra_status"), "SUCCESS")

	def test_request_level_errors_are_recorded_on_each_log(self):
		error = {"code": "ERR0500", "description": "TAN mismatch"}
		invoices = [{"invoiceIdentifier": name, "status": "ERROR"} for name in self.names]
		self.run_batch({"status": "ERROR", "errorMessages": [error], "fiscalisedInvoices": invoices})
		for name in self.names:
			log = frappe.get_doc("MRA Einvoice Log", {"sales_invoice": name})
			self.assertEqual(log.status, "ERROR")
			self.assertIn("ERR0500", log.error_summary)

	def test_invoice_that_fails_to_build_gets_error_and_others_are_sent(self):
		self.broken.add("MRA-BATCH-2")
		self.run_batch(self.accepted_response())
		self.assertEqual(
			[inv["invoiceIdentifier"] for inv in self.sent_payloads[0]], ["MRA-BATCH-1", "MRA-BATCH-3"]
		)
		log = frappe.get_doc("MRA Einvoice Log", {"sales_invoice": "MRA-BATCH-2"})
		self.assertEqual(log.status, "ERRORS")
		self.assertIn("Return Against", log.error_summary)

	def test_unreachable_mra_leaves_invoices_pending_for_retry(self):
		def unreachable(*args, **kwargs):
			raise requests.ConnectionError("connection refused")

		self.run_batch(None, transmit=unreachable)
		for name in self.names:
			self.assertEqual(frappe.db.get_value("Sales Invoice", name, "mra_status"), "PENDING")


class TestMRAEinvoiceLogReadOnly(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def make_log(self, status):
		log = frappe.get_doc({"doctype": "MRA Einvoice Log", "status": status, "invoice_identifier": "X"})
		log.flags.ignore_links = True
		return log.insert(ignore_permissions=True)

	def test_accepted_log_cannot_be_changed(self):
		log = self.make_log("SUCCESS")
		log.error_summary = "edited"
		with self.assertRaisesRegex(frappe.ValidationError, "cannot be changed"):
			log.save(ignore_permissions=True)

	def test_accepted_log_cannot_be_deleted(self):
		log = self.make_log("SUCCESS")
		with self.assertRaisesRegex(frappe.ValidationError, "cannot be deleted"):
			frappe.delete_doc("MRA Einvoice Log", log.name, ignore_permissions=True)

	def test_failed_log_cannot_be_deleted(self):
		log = self.make_log("ERRORS")
		with self.assertRaisesRegex(frappe.ValidationError, "cannot be deleted"):
			frappe.delete_doc("MRA Einvoice Log", log.name, ignore_permissions=True)

	def test_failed_log_can_be_updated_for_resend(self):
		log = self.make_log("ERRORS")
		log.status = "SUCCESS"
		log.save(ignore_permissions=True)


class TestOfflineSend(MRAInvoiceTestCase):
	"""MRA unreachable: invoices stay PENDING and the scheduler sends them in counter order."""

	def setUp(self):
		super().setUp()
		setting = frappe.db.get_value("EBS Setting", {"company": self.company})
		frappe.db.set_value(
			"EBS Setting",
			setting,
			{
				"public_key_certificate": "/private/files/test-mra.crt",
				"enable_invoice_signature": 0,
				"auto_send_to_mra_on_submit": 1,
				"transmit_url": "http://127.0.0.1:9/transmit",
				"token": "cached-token",
				"token_expiry": add_to_date(now_datetime(), hours=2),
			},
		)
		set_encrypted_password(
			"EBS Setting", setting, base64.b64encode(os.urandom(32)).decode(), "mra_encryption_key"
		)

	def status_of(self, name):
		return frappe.db.get_value("Sales Invoice", name, "mra_status")

	def test_connection_failure_stays_pending_with_counter_and_hash(self):
		self.insert_invoice("MRA-HASH-1")
		self.assertEqual(send_queued_invoice("MRA-HASH-1"), "PENDING")
		log = frappe.get_doc("MRA Einvoice Log", {"sales_invoice": "MRA-HASH-1"})
		self.assertEqual(log.status, "PENDING")
		self.assertIn("will retry", log.error_summary)
		self.assertTrue(self.counter_of("MRA-HASH-1"))
		self.assertEqual(self.stored_hash("MRA-HASH-1"), "0")

	def test_submit_marks_pending_without_calling_mra(self):
		doc = self.insert_invoice("MRA-HASH-1")
		create_invoice_log(doc)
		self.assertEqual(self.status_of("MRA-HASH-1"), "PENDING")
		self.assertFalse(frappe.db.exists("MRA Einvoice Log", {"sales_invoice": "MRA-HASH-1"}))

	def test_pending_invoices_follow_counter_then_creation(self):
		for i in (1, 2, 3):
			self.insert_invoice(f"MRA-HASH-{i}").db_set("mra_status", "PENDING")
		send_queued_invoice("MRA-HASH-3")
		self.assertEqual(get_pending_invoices(self.company, 10), ["MRA-HASH-3", "MRA-HASH-1", "MRA-HASH-2"])
		self.assertEqual(get_pending_invoices(self.company, 1), ["MRA-HASH-3"])

	def test_data_error_is_not_retried(self):
		doc = self.insert_invoice("MRA-HASH-1")
		doc.db_set({"mra_status": "PENDING", "is_return": 1})
		self.assertEqual(send_queued_invoice("MRA-HASH-1"), "ERRORS")
		self.assertEqual(get_pending_invoices(self.company, 10), [])

	def test_accepted_invoice_is_not_sent_again(self):
		self.insert_invoice("MRA-HASH-1")
		self.send("MRA-HASH-1")
		counter = self.counter_of("MRA-HASH-1")
		self.assertEqual(send_queued_invoice("MRA-HASH-1"), "SUCCESS")
		self.assertEqual(self.counter_of("MRA-HASH-1"), counter)

	def test_mra_server_error_stays_pending(self):
		class Unavailable(BaseHTTPRequestHandler):
			def do_POST(self):
				self.send_response(503)
				self.end_headers()

			def log_message(self, *args):
				pass

		server = HTTPServer(("127.0.0.1", 0), Unavailable)
		threading.Thread(target=server.handle_request, daemon=True).start()
		frappe.db.set_value(
			"EBS Setting",
			{"company": self.company},
			"transmit_url",
			f"http://127.0.0.1:{server.server_port}/transmit",
		)
		self.insert_invoice("MRA-HASH-1")
		try:
			self.assertEqual(send_queued_invoice("MRA-HASH-1"), "PENDING")
		finally:
			server.server_close()


class TestIntegrity(MRAInvoiceTestCase):
	"""Accepted logs keep a SHA-256 of the request; a rebuild from the invoice must match it."""

	def accept(self, name):
		doc = frappe.get_doc("Sales Invoice", name)
		payload_json = json.dumps(build_mra_invoice_payload(doc))
		log = _reset_or_create_log(doc, payload_json)
		log.db_set({"status": "SUCCESS", "mra_uuid": "IRN-1"})
		doc.db_set({"mra_status": "SUCCESS", "mra_uuid": "IRN-1"})
		return log.name

	def test_log_stores_hash_of_request(self):
		log = frappe.get_doc("MRA Einvoice Log", self.accept(self.insert_invoice("MRA-HASH-1").name))
		self.assertEqual(log.request_hash, get_request_hash(log.request_json))

	def test_untouched_invoice_is_verified(self):
		self.assertEqual(verify_log(self.accept(self.insert_invoice("MRA-HASH-1").name)), "Verified")

	def test_amount_changed_in_database_is_flagged(self):
		log_name = self.accept(self.insert_invoice("MRA-HASH-1").name)
		frappe.db.set_value("Sales Invoice", "MRA-HASH-1", "grand_total", 999)
		self.assertEqual(verify_log(log_name), "Tampered")
		self.assertIn("totalAmtPaid", frappe.db.get_value("MRA Einvoice Log", log_name, "integrity_details"))

	def test_stored_request_changed_in_database_is_flagged(self):
		log_name = self.accept(self.insert_invoice("MRA-HASH-1").name)
		frappe.db.set_value("MRA Einvoice Log", log_name, "request_json", "[]")
		self.assertEqual(verify_log(log_name), "Tampered")

	def test_irn_changed_in_database_is_flagged(self):
		log_name = self.accept(self.insert_invoice("MRA-HASH-1").name)
		frappe.db.set_value("Sales Invoice", "MRA-HASH-1", "mra_uuid", "IRN-2")
		self.assertEqual(verify_log(log_name), "Tampered")

	def test_monitor_counts_tampered(self):
		summary = get_report_summary([{"integrity_status": "Tampered"}, {"integrity_status": "Verified"}])
		self.assertEqual(next(row["value"] for row in summary if row["label"] == "Tampered"), 1)

	def test_failing_log_is_flagged_and_does_not_stop_others(self):
		broken = self.accept(self.insert_invoice("MRA-HASH-1").name)
		healthy = self.accept(self.insert_invoice("MRA-HASH-2").name)
		frappe.db.set_value("MRA Einvoice Log", broken, "request_json", "not json")
		frappe.db.set_value("MRA Einvoice Log", broken, "request_hash", get_request_hash("not json"))
		verify_all_logs()
		self.assertEqual(frappe.db.get_value("MRA Einvoice Log", broken, "integrity_status"), "Tampered")
		self.assertIn(
			"Integrity check failed", frappe.db.get_value("MRA Einvoice Log", broken, "integrity_details")
		)
		self.assertEqual(frappe.db.get_value("MRA Einvoice Log", healthy, "integrity_status"), "Verified")


class TestIssueDate(MRAInvoiceTestCase):
	"""MRA gets the server submit time as the issue date, never the user-editable posting date."""

	def setUp(self):
		super().setUp()
		frappe.db.set_value("EBS Setting", {"company": self.company}, "auto_send_to_mra_on_submit", 0)

	def submit(self, name, posting_date):
		doc = self.insert_invoice(name, posting_date=posting_date)
		create_invoice_log(doc)
		return frappe.get_doc("Sales Invoice", name)

	def test_submit_records_issue_time(self):
		before = now_datetime().replace(microsecond=0)
		doc = self.submit("MRA-HASH-1", "2026-11-01")
		self.assertGreaterEqual(get_datetime(doc.mra_issued_on), before)

	def test_back_dated_invoice_reaches_mra_with_submit_time(self):
		doc = self.submit("MRA-HASH-1", "2020-01-01")
		issued = build_mra_invoice_payload(doc)[0]["dateTimeInvoiceIssued"]
		self.assertEqual(issued, get_datetime(doc.mra_issued_on).strftime("%Y%m%d %H:%M:%S"))
		self.assertFalse(issued.startswith("2020"))

	def test_previous_note_hash_uses_issue_time(self):
		doc = self.submit("MRA-HASH-1", "2020-01-01")
		expected = _compute_previous_note_hash(doc, "STD")
		doc.db_set("mra_issued_on", add_to_date(doc.mra_issued_on, hours=1))
		self.assertNotEqual(
			_compute_previous_note_hash(frappe.get_doc("Sales Invoice", doc.name), "STD"), expected
		)

	def test_invoice_submitted_before_the_field_uses_posting_date(self):
		doc = self.insert_invoice("MRA-HASH-1", posting_date="2026-10-05")
		self.assertEqual(build_mra_invoice_payload(doc)[0]["dateTimeInvoiceIssued"], "20261005 10:00:00")

	def test_disabled_ebs_setting_still_records_issue_time(self):
		frappe.db.set_value("EBS Setting", {"company": self.company}, "disabled", 1)
		doc = self.submit("MRA-HASH-1", "2020-01-01")
		self.assertTrue(doc.mra_issued_on)
