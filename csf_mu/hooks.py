app_name = "csf_mu"
app_title = "CSF MU"
app_publisher = "Aakvatech"
app_description = "Country Specific Functionality Mauritius"
app_email = "info@aakvatech.com"
app_license = "mit"

# Apps
# ------------------

required_apps = ["erpnext"]

# Each item in the list will be shown as an app in the apps page
add_to_apps_screen = [
    {
        "name": "csf_mu",
        "logo": "/assets/csf_mu/images/csf-mu-app-icon.svg",
        "title": "CSF MU",
        "route": "/app/mra-integration",
    }
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/csf_mu/css/csf_mu.css"
# app_include_js = "/assets/csf_mu/js/csf_mu.js"

# include js, css files in header of web template
# web_include_css = "/assets/csf_mu/css/csf_mu.css"
# web_include_js = "/assets/csf_mu/js/csf_mu.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "csf_mu/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {"Company": "csf_mu/company.js", "Sales Invoice": "csf_mu/sales_invoice.js"}
doctype_list_js = {"Sales Invoice": "csf_mu/sales_invoice_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "csf_mu/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "csf_mu.utils.jinja_methods",
# 	"filters": "csf_mu.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "csf_mu.install.before_install"
after_install = "csf_mu.patches.custom_fields.create_csf_mu_custom_fields.execute"

# Uninstallation
# ------------

# before_uninstall = "csf_mu.uninstall.before_uninstall"
# after_uninstall = "csf_mu.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "csf_mu.utils.before_app_install"
# after_app_install = "csf_mu.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "csf_mu.utils.before_app_uninstall"
# after_app_uninstall = "csf_mu.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "csf_mu.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Sales Invoice": {
		"validate": [
			"csf_mu.csf_mu.utils.mra_tax.validate_sales_invoice_items_for_mra",
			"csf_mu.csf_mu.utils.vat_claim_lock.validate_sales_invoice_claims",
		],
		"before_submit": "csf_mu.csf_mu.utils.vat_return.set_sales_invoice_vat_return_types",
		"on_submit": "csf_mu.csf_mu.utils.mra_invoice.create_invoice_log",
		"before_cancel": [
			"csf_mu.csf_mu.utils.mra_invoice.before_cancel_invoice",
			"csf_mu.csf_mu.utils.vat_claim_lock.before_cancel_invoice",
		],
	},
	"Purchase Invoice": {
		"validate": [
			"csf_mu.csf_mu.utils.vat_return.set_purchase_invoice_vat_claim_dates",
			"csf_mu.csf_mu.utils.vat_claim_lock.validate_purchase_invoice_claims",
		],
		"before_submit": "csf_mu.csf_mu.utils.vat_return.set_purchase_invoice_vat_return_types",
		"before_cancel": "csf_mu.csf_mu.utils.vat_claim_lock.before_cancel_invoice",
	},
}

after_migrate = "csf_mu.patches.custom_fields.create_csf_mu_custom_fields.execute"

# Scheduled Tasks
# ---------------

scheduler_events = {
	"hourly": ["csf_mu.csf_mu.utils.mra_invoice.send_pending_invoices"],
	"daily": ["csf_mu.csf_mu.utils.mra_integrity.verify_all_logs"],
}

# scheduler_events = {
# 	"all": [
# 		"csf_mu.tasks.all"
# 	],
# 	"daily": [
# 		"csf_mu.tasks.daily"
# 	],
# 	"hourly": [
# 		"csf_mu.tasks.hourly"
# 	],
# 	"weekly": [
# 		"csf_mu.tasks.weekly"
# 	],
# 	"monthly": [
# 		"csf_mu.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "csf_mu.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "csf_mu.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "csf_mu.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["csf_mu.utils.before_request"]
# after_request = ["csf_mu.utils.after_request"]

# Job Events
# ----------
# before_job = ["csf_mu.utils.before_job"]
# after_job = ["csf_mu.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"csf_mu.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []
