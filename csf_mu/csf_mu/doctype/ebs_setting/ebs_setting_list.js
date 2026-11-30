frappe.listview_settings["EBS Setting"] = {
	add_fields: ["disabled", "sandbox"],
	get_indicator(doc) {
		if (doc.disabled) {
			return [__("Disabled"), "gray", "disabled,=,1"];
		}
		if (doc.sandbox) {
			return [__("Sandbox"), "orange", "sandbox,=,1|disabled,=,0"];
		}
		return [__("Live"), "green", "sandbox,=,0|disabled,=,0"];
	},
};
