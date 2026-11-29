import frappe
from frappe.utils.password import get_decrypted_password

LEGACY_DOCTYPE = "CSF MU Settings Detail"
URL_FIELDS = ("auth_url", "transmit_url")
VALUE_FIELDS = (
	"username",
	"ebs_mra_id",
	"area_code",
	"public_key_certificate",
	"enable_invoice_signature",
	"private_key_file",
	"token",
	"token_expiry",
	"mra_invoice_counter",
	"max_invoices_per_request",
	"enable_prf_trn",
	"auto_send_to_mra_on_submit",
)


def execute():
	"""Copy each legacy CSF MU Settings Detail row and the CSF MU Settings URLs into a per-company EBS Setting."""
	if not frappe.db.table_exists(LEGACY_DOCTYPE):
		return

	singles = frappe.qb.DocType("Singles")
	legacy_url_filter = (singles.doctype == "CSF MU Settings") & singles.field.isin(URL_FIELDS)
	url_rows = frappe.qb.from_(singles).select(singles.field, singles.value).where(legacy_url_filter).run()
	legacy_urls = {field: value for field, value in url_rows if value}

	legacy = frappe.qb.DocType(LEGACY_DOCTYPE)
	rows = (
		frappe.qb.from_(legacy)
		.select(legacy.name, legacy.company, *(legacy[field] for field in VALUE_FIELDS))
		.where(legacy.company.isnotnull() & (legacy.company != ""))
		.orderby(legacy.idx)
		.run(as_dict=True)
	)

	for row in rows:
		if not frappe.db.exists("EBS Setting", row.company):
			create_ebs_setting(row, legacy_urls)

	frappe.qb.from_(singles).delete().where(legacy_url_filter).run()


def create_ebs_setting(row, legacy_urls):
	doc = frappe.new_doc("EBS Setting")
	doc.company = row.company
	doc.update({field: row[field] for field in VALUE_FIELDS})
	doc.update(legacy_urls)
	doc.password = get_decrypted_password(LEGACY_DOCTYPE, row.name, "password")
	doc.mra_encryption_key = get_decrypted_password(
		LEGACY_DOCTYPE, row.name, "mra_encryption_key", raise_exception=False
	)
	# Legacy public key files fail validation; move_ebs_key_files_to_private fixes them next.
	doc.flags.ignore_validate = True
	doc.insert(ignore_permissions=True)
