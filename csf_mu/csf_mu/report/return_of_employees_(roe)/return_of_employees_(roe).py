import erpnext
import frappe
from frappe import _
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
			"label": _("SN"),
			"fieldname": "sn",
			"fieldtype": "Int",
			"width": 70,
		},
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
			"label": _("Total Gross Pay"),
			"fieldname": "total_gross_pay",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 170,
		},
		{
			"label": _("Total PAYE"),
			"fieldname": "total_paye",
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
	detail = frappe.qb.DocType("Salary Detail")

	query = (
		frappe.qb.from_(slip)
		.left_join(detail)
		.on(
			(detail.parent == slip.name)
			& (detail.parenttype == "Salary Slip")
			& (detail.parentfield == "deductions")
			& detail.salary_component.isin(get_paye_components())
		)
		.select(
			slip.employee.as_("employee_id"),
			slip.employee_name,
			slip.department,
			slip.designation,
			Sum(slip.gross_pay).as_("total_gross_pay"),
			Sum(Coalesce(detail.amount, 0)).as_("total_paye"),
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
	for field in ("employee", "department", "designation"):
		if filters.get(field):
			query = query.where(slip[field] == filters.get(field))

	rows = query.run(as_dict=True)

	for index, row in enumerate(rows, start=1):
		row.sn = index
		row.total_gross_pay = flt(row.total_gross_pay)
		row.total_paye = flt(row.total_paye)
		row.currency = currency

	return rows


def get_paye_components():
	components = frappe.get_all(
		"Salary Component",
		filters={"type": "Deduction"},
		pluck="name",
	)

	paye_components = [component for component in components if "PAYE" in component.upper()]
	if paye_components:
		return paye_components

	return ["PAYE", "PAYE Payable"]
