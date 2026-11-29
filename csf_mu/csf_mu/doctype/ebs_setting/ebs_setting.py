import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class EBSSetting(Document):
	def validate(self):
		self.validate_invoice_counter()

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
