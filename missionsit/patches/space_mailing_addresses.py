# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Put a line break in the source after each line of a stored mailing address.

The table of a postal mailing shows the address on one row, and ran the lines together without one.
"""

import frappe


def execute() -> None:
	frappe.db.sql(
		"""update `tabMit Correspondence Postal Mailing Recipient`
		set address_display = replace(replace(address_display, '<br>\n', '<br>'), '<br>', '<br>\n')
		where address_display like '%<br>%'"""
	)
