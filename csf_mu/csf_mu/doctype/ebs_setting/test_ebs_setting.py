import base64
import os
from datetime import timedelta
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import now_datetime
from frappe.utils.password import set_encrypted_password

from csf_mu.csf_mu.doctype.ebs_setting.ebs_setting import get_company_mra_settings
from csf_mu.csf_mu.utils.mra_api import _aes_ecb_encrypt, get_token_and_mra_key, transmit_invoice
from csf_mu.csf_mu.utils.mra_payload import _reserve_invoice_counter
from csf_mu.patches.migrate_settings_detail_to_ebs_setting import LEGACY_DOCTYPE
from csf_mu.patches.migrate_settings_detail_to_ebs_setting import execute as migrate_legacy_settings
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

	def test_new_setting_has_default_mra_urls(self):
		new_setting = frappe.new_doc("EBS Setting")
		self.assertEqual(
			new_setting.auth_url, "https://vfisc.mra.mu/einvoice-token-service/token-api/generate-token"
		)
		self.assertEqual(new_setting.transmit_url, "https://vfisc.mra.mu/realtime/invoice/transmit")
		self.assertEqual(self.setting.auth_url, new_setting.auth_url)

	def test_migration_patch_copies_legacy_row_and_urls(self):
		if not frappe.db.table_exists(LEGACY_DOCTYPE):
			self.skipTest("No legacy CSF MU Settings Detail table on this site")

		legacy_company = frappe.db.get_value(
			"Company", {"name": ("not in", frappe.get_all("EBS Setting", pluck="name"))}
		)
		if not legacy_company:
			self.skipTest("Every Company already has an EBS Setting")
		legacy = frappe.qb.DocType(LEGACY_DOCTYPE)
		frappe.qb.into(legacy).columns(
			legacy.name,
			legacy.parent,
			legacy.parenttype,
			legacy.parentfield,
			legacy.company,
			legacy.username,
			legacy.ebs_mra_id,
			legacy.area_code,
			legacy.public_key_certificate,
			legacy.max_invoices_per_request,
			legacy.mra_invoice_counter,
		).insert(
			"_test_legacy_row",
			"CSF MU Settings",
			"CSF MU Settings",
			"settings_details",
			legacy_company,
			"legacy-user",
			"LEGACY-EBS",
			"200",
			"/private/files/legacy.crt",
			250,
			42,
		).run()
		set_encrypted_password(LEGACY_DOCTYPE, "_test_legacy_row", "legacy-pass", "password")
		singles = frappe.qb.DocType("Singles")
		frappe.qb.into(singles).insert("CSF MU Settings", "auth_url", "https://legacy/auth").run()
		frappe.qb.into(singles).insert("CSF MU Settings", "transmit_url", "https://legacy/transmit").run()

		migrate_legacy_settings()

		setting = frappe.get_doc("EBS Setting", legacy_company)
		self.assertEqual(
			(setting.username, setting.ebs_mra_id, setting.area_code), ("legacy-user", "LEGACY-EBS", "200")
		)
		self.assertEqual((setting.max_invoices_per_request, setting.mra_invoice_counter), (250, 42))
		self.assertEqual(setting.get_password("password"), "legacy-pass")
		self.assertEqual(
			(setting.auth_url, setting.transmit_url), ("https://legacy/auth", "https://legacy/transmit")
		)
		self.assertFalse(
			frappe.db.exists(
				"Singles", {"doctype": "CSF MU Settings", "field": ("in", ["auth_url", "transmit_url"])}
			)
		)

	def test_transmit_uses_company_urls(self):
		self.setting.db_set({"auth_url": "https://company/auth", "transmit_url": "https://company/transmit"})
		with (
			patch(
				"csf_mu.csf_mu.utils.mra_api.get_token_and_mra_key", return_value=("token", os.urandom(32))
			),
			patch("csf_mu.csf_mu.utils.mra_api.requests.post") as post,
		):
			post.return_value.status_code = 200
			post.return_value.json.return_value = {}
			transmit_invoice("[]", "", TEST_COMPANY)
		self.assertEqual(post.call_args.args[0], "https://company/transmit")

	def test_token_and_encryption_key_are_cached(self):
		aes_key, mra_key = b"a" * 32, b"m" * 32
		expiry = (now_datetime() + timedelta(hours=2)).strftime("%Y%m%d %H:%M:%S")
		encrypted_key = base64.b64encode(_aes_ecb_encrypt(aes_key, base64.b64encode(mra_key))).decode()
		with (
			patch("csf_mu.csf_mu.utils.mra_api._resolve_file_path", return_value=__file__),
			patch("csf_mu.csf_mu.utils.mra_api._load_public_key") as load_public_key,
			patch(
				"csf_mu.csf_mu.utils.mra_api.os.urandom",
				side_effect=lambda size, real_urandom=os.urandom: (
					aes_key if size == 32 else real_urandom(size)
				),
			),
			patch("csf_mu.csf_mu.utils.mra_api.requests.post") as post,
		):
			load_public_key.return_value.encrypt.return_value = b"encrypted-login"
			post.return_value.status_code = 200
			post.return_value.json.return_value = {
				"status": "SUCCESS",
				"token": "test-token",
				"expiryDate": expiry,
				"key": encrypted_key,
			}
			first = get_token_and_mra_key(TEST_COMPANY)
			second = get_token_and_mra_key(TEST_COMPANY)

		self.assertEqual(first, ("test-token", mra_key))
		self.assertEqual(second, ("test-token", mra_key))
		self.assertEqual(post.call_count, 1)

	def test_disabled_setting_is_treated_as_not_configured(self):
		self.setting.disabled = 1
		self.setting.save()
		self.assertIsNone(get_company_mra_settings(TEST_COMPANY, throw=False))
		self.assertRaisesRegex(frappe.ValidationError, "disabled", get_company_mra_settings, TEST_COMPANY)

		self.setting.disabled = 0
		self.setting.save()
		self.assertEqual(get_company_mra_settings(TEST_COMPANY).name, TEST_COMPANY)

	def test_invoice_path_increments_counter(self):
		self.assertEqual(_reserve_invoice_counter(TEST_COMPANY), 11)
		self.assertEqual(_reserve_invoice_counter(TEST_COMPANY), 12)
		self.assertEqual(frappe.db.get_value("EBS Setting", TEST_COMPANY, "mra_invoice_counter"), 12)
