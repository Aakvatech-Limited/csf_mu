import frappe
from frappe import _

SETTINGS_DOCTYPE = "CSF MU Settings"


def get_mra_settings():
	return frappe.get_single(SETTINGS_DOCTYPE)


def get_company_mra_settings(company, throw=True, for_update=False):
	if not company:
		if throw:
			frappe.throw(_("Company is required to resolve EBS Setting."))
		return None

	if not frappe.db.exists("EBS Setting", company):
		if throw:
			frappe.throw(_("EBS Setting not configured for company: {0}.").format(company))
		return None

	return frappe.get_doc("EBS Setting", company, for_update=for_update)
