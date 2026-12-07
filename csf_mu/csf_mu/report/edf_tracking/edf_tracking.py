import erpnext
import frappe
from frappe import _
from frappe.query_builder.custom import ConstantColumn
from frappe.query_builder.functions import Coalesce, Sum
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)

	currency = erpnext.get_company_currency(filters.company)
	columns = get_columns()
	data = get_data(filters, currency)

	return columns, data


def validate_filters(filters):
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("From Date and To Date are required."))
	if not filters.get("company"):
		frappe.throw(_("Company is required."))


def get_columns():
	return [
		{
			"label": _("Employee ID"),
			"fieldname": "employee_id",
			"fieldtype": "Link",
			"options": "Employee",
			"width": 140,
		},
		{
			"label": _("Employee Name"),
			"fieldname": "employee_name",
			"fieldtype": "Data",
			"width": 220,
		},
		{
			"label": _("Department"),
			"fieldname": "department",
			"fieldtype": "Link",
			"options": "Department",
			"width": 160,
		},
		{
			"label": _("Designation"),
			"fieldname": "designation",
			"fieldtype": "Link",
			"options": "Designation",
			"width": 160,
		},
		{
			"label": _("Total Emoluments"),
			"fieldname": "total_emoluments",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 170,
		},
		{
			"label": _("EDF Rate"),
			"fieldname": "edf_rate",
			"fieldtype": "Percent",
			"width": 120,
		},
		{
			"label": _("EDF Contribution"),
			"fieldname": "edf_contribution",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 170,
		},
		{
			"label": _("Currency"),
			"fieldname": "currency",
			"fieldtype": "Data",
			"hidden": 1,
		},
	]


def get_data(filters, currency):
	slip = frappe.qb.DocType("Salary Slip")
	employee = frappe.qb.DocType("Employee")
	rate_field = get_employee_edf_rate_field()
	rate = Coalesce(employee[rate_field], 0) if rate_field else ConstantColumn(0)

	query = (
		frappe.qb.from_(slip)
		.left_join(employee)
		.on(employee.name == slip.employee)
		.select(
			slip.employee.as_("employee_id"),
			slip.employee_name,
			slip.department,
			slip.designation,
			Sum(slip.gross_pay).as_("total_emoluments"),
			rate.as_("edf_rate"),
		)
		.where(
			(slip.docstatus == 1)
			& (slip.company == filters.get("company"))
			& (slip.start_date >= filters.get("from_date"))
			& (slip.end_date <= filters.get("to_date"))
		)
		.groupby(slip.employee, slip.employee_name, slip.department, slip.designation)
		.orderby(slip.employee)
	)
	if rate_field:
		query = query.groupby(employee[rate_field])
	for field in ("employee", "department", "designation"):
		if filters.get(field):
			query = query.where(slip[field] == filters.get(field))

	rows = query.run(as_dict=True)

	for row in rows:
		row.total_emoluments = flt(row.total_emoluments)
		row.edf_rate = flt(row.edf_rate)
		row.edf_contribution = flt(row.total_emoluments * row.edf_rate / 100)
		row.currency = currency

	return rows


def get_employee_edf_rate_field():
	candidates = [
		"edf_rate",
		"custom_edf_rate",
		"edf_contribution_rate",
		"custom_edf_contribution_rate",
	]

	for fieldname in candidates:
		if frappe.db.has_column("Employee", fieldname):
			return fieldname

	return None
