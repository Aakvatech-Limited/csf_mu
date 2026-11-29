import frappe
from frappe import _


def get_company_mra_settings(company, throw=True, for_update=False):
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
