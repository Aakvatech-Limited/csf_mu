import frappe

from csf_mu.csf_mu.doctype.ebs_setting.ebs_setting import KEY_FILE_FIELDS


def execute():
	"""Move public EBS Setting certificate and key files to private storage."""
	for setting in frappe.get_all("EBS Setting", fields=["name", *KEY_FILE_FIELDS]):
		for fieldname in KEY_FILE_FIELDS:
			file_url = setting[fieldname]
			if file_url and file_url.startswith("/files/"):
				move_file_to_private(setting.name, fieldname, file_url)


def move_file_to_private(setting_name, fieldname, file_url):
	file_doc = frappe.get_doc("File", {"file_url": file_url})
	file_doc.is_private = 1
	file_doc.save(ignore_permissions=True)
	frappe.db.set_value("EBS Setting", setting_name, fieldname, file_doc.file_url, update_modified=False)
