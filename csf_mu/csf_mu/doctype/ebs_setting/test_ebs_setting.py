import frappe
from frappe.tests.utils import FrappeTestCase

from csf_mu.csf_mu.utils.mra_payload import _reserve_invoice_counter

TEST_COMPANY = "_Test EBS Setting Company"


class TestEBSSetting(FrappeTestCase):
	def setUp(self):
		self.setting = frappe.get_doc(
			{
				"doctype": "EBS Setting",
				"company": TEST_COMPANY,
				"username": "test-user",
				"password": "test-pass",
				"ebs_mra_id": "TEST-EBS",
				"area_code": "100",
				"public_key_certificate": "/private/files/test-mra.crt",
				"max_invoices_per_request": 500,
				"mra_invoice_counter": 10,
			}
		)
		self.setting.flags.ignore_links = True
		self.setting.insert(ignore_permissions=True)

	def tearDown(self):
		frappe.db.rollback()

	def test_lower_counter_is_rejected(self):
		self.setting.mra_invoice_counter = 9
		self.assertRaises(frappe.ValidationError, self.setting.save)

	def test_same_or_higher_counter_is_allowed(self):
		self.setting.save()
		self.setting.mra_invoice_counter = 11
		self.setting.save()
		self.assertEqual(frappe.db.get_value("EBS Setting", TEST_COMPANY, "mra_invoice_counter"), 11)

	def test_stale_form_cannot_roll_counter_back(self):
		self.assertEqual(_reserve_invoice_counter(TEST_COMPANY), 11)
		self.setting.username = "changed-user"
		self.assertRaises(frappe.ValidationError, self.setting.save)

	def test_invoice_path_increments_counter(self):
		self.assertEqual(_reserve_invoice_counter(TEST_COMPANY), 11)
		self.assertEqual(_reserve_invoice_counter(TEST_COMPANY), 12)
		self.assertEqual(frappe.db.get_value("EBS Setting", TEST_COMPANY, "mra_invoice_counter"), 12)
