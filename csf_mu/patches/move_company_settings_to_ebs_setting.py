import frappe

LEGACY_DOCTYPE = "CSF MU Company Settings"
VAT_FIELDS = (
	"default_recovery_percentage",
	"vat_reconciliation_tolerance",
	"auto_allocate_rounding_difference",
	"block_unexplained_vat_differences",
)


def execute():
	"""Copy VAT filing defaults into each company's EBS Setting, then remove the legacy DocType."""
	if frappe.db.table_exists(LEGACY_DOCTYPE):
		for row in frappe.db.get_all(LEGACY_DOCTYPE, fields=["company", *VAT_FIELDS]):
			copy_vat_defaults(row)
	frappe.delete_doc("DocType", LEGACY_DOCTYPE, ignore_missing=True, force=True)
	frappe.db.sql_ddl(f"DROP TABLE IF EXISTS `tab{LEGACY_DOCTYPE}`")


def copy_vat_defaults(row):
	values = {field: row[field] for field in VAT_FIELDS}
	if frappe.db.exists("EBS Setting", row.company):
		frappe.db.set_value("EBS Setting", row.company, values, update_modified=False)
		return
	setting = frappe.get_doc({"doctype": "EBS Setting", "company": row.company, "disabled": 1, **values})
	# MRA credentials are entered later; the new record is disabled so nothing is sent.
	setting.flags.ignore_mandatory = True
	setting.insert(ignore_permissions=True)
