import frappe
from frappe.tests import IntegrationTestCase

from csf_mu.csf_mu.utils.mra_invoice import before_cancel_invoice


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
