// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

const KEY_FILE_FIELDS = ["public_key_certificate", "private_key_file"];

// MRA requirement 11: show only whether a key file is set, never a link to it.
function show_key_file_state(frm) {
	KEY_FILE_FIELDS.forEach((fieldname) => {
		frm.fields_dict[fieldname].$value
			?.find(".attached-file-link")
			.text(__("Set"))
			.removeAttr("href");
		frm.set_df_property(fieldname, "description", frm.doc[fieldname] ? "" : __("Not set"));
	});
}

frappe.ui.form.on("EBS Setting", {
	refresh: show_key_file_state,
	public_key_certificate: show_key_file_state,
	private_key_file: show_key_file_state,
});
