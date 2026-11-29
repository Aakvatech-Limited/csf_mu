import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

KEY_FILE_FIELDS = ("public_key_certificate", "private_key_file")


class EBSSetting(Document):
	def validate(self):
		self.validate_invoice_counter()
		self.validate_key_files_are_private()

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
