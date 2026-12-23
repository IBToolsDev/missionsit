# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Move the text of campaign updates from the field `update` to `update_text`.

The old name hid Frappe's own doc.update(), so a list or another program could not change an update. Frappe
reads every column of a table into a record, so the old column goes away too. It runs before
publish_shown_pictures, which looks for the pictures in the text.
"""

import frappe
from frappe.model.utils.rename_field import rename_field

UPDATE = "Mit Web App Campaign Update"


def execute():
	if not frappe.db.has_column(UPDATE, "update"):
		return
	rename_field(UPDATE, "update", "update_text")
	frappe.db.sql_ddl(f"alter table `tab{UPDATE}` drop column `update`")
	frappe.client_cache.delete_value(f"table_columns::tab{UPDATE}")
