import frappe
from frappe.tests import IntegrationTestCase

from csf_mu.csf_mu.utils.vat_filing_engine import get_company_vat_filing_defaults
from csf_mu.patches.move_company_settings_to_ebs_setting import copy_vat_defaults


class TestEBSVatFilingDefaults(IntegrationTestCase):
	"""VAT filing defaults live in each company's EBS Setting."""

	def setUp(self):
		self.company = frappe.get_all("Company", pluck="name", limit=1)[0]
		frappe.db.delete("EBS Setting", {"company": self.company})

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def as_user_with_roles(self, *roles):
		email = "vat-defaults-test@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": "VAT",
					"send_welcome_email": 0,
					"user_type": "System User",
				}
			).insert(ignore_permissions=True)
		# Roles can be disabled on client data; enable them for this rolled-back test.
		frappe.db.set_value("Role", {"name": ("in", roles)}, "disabled", 0)
		user = frappe.get_doc("User", email)
		user.set("roles", [])
		user.add_roles(*roles)
		frappe.set_user(email)

	def make_setting(self, **values):
		setting = frappe.get_doc({"doctype": "EBS Setting", "company": self.company, **values})
		setting.flags.ignore_mandatory = True
		return setting.insert(ignore_permissions=True)

	def test_recovery_percentage_above_100_is_rejected(self):
		with self.assertRaisesRegex(frappe.ValidationError, "between 0 and 100"):
			self.make_setting(default_recovery_percentage=101)

	def test_negative_tolerance_is_rejected(self):
		with self.assertRaisesRegex(frappe.ValidationError, "cannot be negative"):
			self.make_setting(vat_reconciliation_tolerance=-1)

	def test_new_filing_takes_defaults_from_ebs_setting(self):
		self.make_setting(default_recovery_percentage=60, vat_reconciliation_tolerance=2)
		filing = frappe.new_doc("VAT Return Filing")
		filing.company = self.company
		filing._apply_company_defaults()
		self.assertEqual((filing.recovery_percentage, filing.vat_reconciliation_tolerance), (60, 2))

	def test_new_filing_without_ebs_setting_is_rejected(self):
		filing = frappe.new_doc("VAT Return Filing")
		filing.company = self.company
		with self.assertRaisesRegex(frappe.ValidationError, "Ask the IT team"):
			filing._apply_company_defaults()

	def test_patch_creates_disabled_setting_for_company_without_one(self):
		copy_vat_defaults(
			frappe._dict(
				company=self.company,
				default_recovery_percentage=75,
				vat_reconciliation_tolerance=1.25,
				auto_allocate_rounding_difference=0,
				block_unexplained_vat_differences=1,
			)
		)
		setting = frappe.get_doc("EBS Setting", self.company)
		self.assertEqual((setting.disabled, setting.default_recovery_percentage), (1, 75))

	def test_accounts_manager_gets_defaults_without_reading_ebs_setting(self):
		self.make_setting(default_recovery_percentage=60)
		self.as_user_with_roles("Accounts Manager")
		self.assertFalse(frappe.has_permission("EBS Setting", "read"))
		self.assertEqual(get_company_vat_filing_defaults(self.company).default_recovery_percentage, 60)

	def test_user_who_cannot_create_filings_is_refused(self):
		self.make_setting()
		self.as_user_with_roles("Blogger")
		with self.assertRaises(frappe.PermissionError):
			get_company_vat_filing_defaults(self.company)
