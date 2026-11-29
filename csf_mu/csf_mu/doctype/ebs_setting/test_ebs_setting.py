import os

import frappe
from frappe.tests.utils import FrappeTestCase

from csf_mu.csf_mu.utils.mra_payload import _reserve_invoice_counter
from csf_mu.patches.move_ebs_key_files_to_private import execute as move_key_files_to_private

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
		for folder in ("public", "private"):
			for file_name in getattr(self, "test_file_names", []):
				path = frappe.get_site_path(folder, "files", file_name)
				if os.path.exists(path):
					os.remove(path)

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

	def test_public_key_file_is_rejected(self):
		self.setting.public_key_certificate = "/files/test-mra.crt"
		self.assertRaises(frappe.ValidationError, self.setting.save)
		self.setting.reload()
		self.setting.private_key_file = "/files/test-mra.key"
		self.assertRaises(frappe.ValidationError, self.setting.save)

	def test_private_or_empty_key_file_is_allowed(self):
		self.setting.private_key_file = "/private/files/test-mra.key"
		self.setting.save()
		self.setting.private_key_file = ""
		self.setting.save()

	def test_patch_moves_public_key_file_to_private(self):
		file_doc = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"ebs-test-{frappe.generate_hash(length=8)}.key",
				"content": "test-key",
				"is_private": 0,
			}
		).insert(ignore_permissions=True)
		self.test_file_names = [file_doc.file_name]
		frappe.db.set_value("EBS Setting", TEST_COMPANY, "private_key_file", file_doc.file_url)

		move_key_files_to_private()

		private_url = f"/private/files/{file_doc.file_name}"
		self.assertEqual(frappe.db.get_value("File", file_doc.name, "file_url"), private_url)
		self.assertEqual(frappe.db.get_value("EBS Setting", TEST_COMPANY, "private_key_file"), private_url)
		self.assertTrue(os.path.exists(frappe.get_site_path("private", "files", file_doc.file_name)))
		self.assertFalse(os.path.exists(frappe.get_site_path("public", "files", file_doc.file_name)))

	def test_invoice_path_increments_counter(self):
		self.assertEqual(_reserve_invoice_counter(TEST_COMPANY), 11)
		self.assertEqual(_reserve_invoice_counter(TEST_COMPANY), 12)
		self.assertEqual(frappe.db.get_value("EBS Setting", TEST_COMPANY, "mra_invoice_counter"), 12)
