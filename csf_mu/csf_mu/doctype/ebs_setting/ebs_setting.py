import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

KEY_FILE_FIELDS = ("public_key_certificate", "private_key_file")


class EBSSetting(Document):
	def validate(self):
		self.validate_invoice_counter()
		self.validate_key_files_are_private()
		self.validate_vat_filing_defaults()

	def validate_vat_filing_defaults(self):
		if not 0 <= flt(self.default_recovery_percentage) <= 100:
			frappe.throw(_("Default recovery percentage must be between 0 and 100"))
		if flt(self.vat_reconciliation_tolerance) < 0:
			frappe.throw(_("VAT reconciliation tolerance cannot be negative"))

	def validate_key_files_are_private(self):
		for fieldname in KEY_FILE_FIELDS:
			file_url = self.get(fieldname)
			if file_url and not file_url.startswith("/private/files/"):
				frappe.throw(
					_("{0} must be a private file. Upload it again with Is Private ticked.").format(
						_(self.meta.get_label(fieldname))
					),
					frappe.ValidationError,
				)

	def validate_invoice_counter(self):
		"""Block lowering the MRA invoice counter; MRA rejects reused counters."""
		if self.is_new():
			return
		stored_counter = cint(frappe.db.get_value("EBS Setting", self.name, "mra_invoice_counter"))
		if cint(self.mra_invoice_counter) < stored_counter:
			frappe.throw(
				_(
					"Invoice Counter cannot be lowered from {0} to {1}. Reload the form to get the current value."
				).format(stored_counter, cint(self.mra_invoice_counter)),
				frappe.ValidationError,
			)


def get_company_mra_settings(company, throw=True, for_update=False):
	"""Return the company's enabled EBS Setting, or None / throw when missing or disabled."""
	if not company:
		if throw:
			frappe.throw(_("Company is required to resolve EBS Setting."))
		return None

	if not frappe.db.exists("EBS Setting", company):
		if throw:
			frappe.throw(_("EBS Setting not configured for company: {0}.").format(company))
		return None

	setting = frappe.get_doc("EBS Setting", company, for_update=for_update)
	if setting.disabled:
		if throw:
			frappe.throw(_("EBS Setting for company {0} is disabled.").format(company))
		return None
	return setting
