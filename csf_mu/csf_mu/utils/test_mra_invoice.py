import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date

from csf_mu.csf_mu.utils.mra_invoice import _send_batch_invoice, before_cancel_invoice
from csf_mu.csf_mu.utils.mra_payload import (
	_compute_previous_note_hash,
	_get_invoice_counter,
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


class TestPreviousNoteHash(IntegrationTestCase):
	"""Chain links each send to the invoice MRA accepted most recently; counters never change."""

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

	def test_failed_log_can_be_updated_for_resend(self):
		log = self.make_log("ERRORS")
		log.status = "SUCCESS"
		log.save(ignore_permissions=True)
