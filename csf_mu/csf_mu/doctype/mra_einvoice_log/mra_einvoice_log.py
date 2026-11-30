import frappe
from frappe import _
from frappe.model.document import Document


class MRAEinvoiceLog(Document):
	"""Send log of one invoice; read-only once MRA accepts it, because the hash chain follows its order."""

	def validate(self):
		if not self.is_new() and self.is_accepted_in_db:
			frappe.throw(
				_("MRA Einvoice Log {0} is accepted by MRA and cannot be changed.").format(self.name)
			)

	def on_trash(self):
		if self.is_accepted_in_db:
			frappe.throw(
				_("MRA Einvoice Log {0} is accepted by MRA and cannot be deleted.").format(self.name)
			)

	@property
	def is_accepted_in_db(self):
		return frappe.db.get_value("MRA Einvoice Log", self.name, "status") == "SUCCESS"
