# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Reading the module settings pages of Configs (Mit Configs Trips Settings and the others).

A module names its page once, `SETTINGS = ModuleSettings("Mit Configs Trips Settings")`, and reads a field
like a constant: `SETTINGS.soon_days`. A page that was never saved reads as its defaults, which are the numbers
the app used before it had the page.
"""

import frappe
from frappe.utils import cint


class ModuleSettings:
	"""One module settings page, read field by field."""

	def __init__(self, doctype: str):
		self.doctype = doctype

	def __getattr__(self, fieldname: str) -> int | bool:
		"""A switch as True or False; a number, or its default when the field is empty or 0."""
		field = None if fieldname.startswith("_") else frappe.get_meta(self.doctype).get_field(fieldname)
		if not field:
			raise AttributeError(fieldname)
		value = cint(frappe.get_cached_doc(self.doctype).get(fieldname))
		if field.fieldtype == "Check":
			return bool(value)
		return value or cint(field.default)
