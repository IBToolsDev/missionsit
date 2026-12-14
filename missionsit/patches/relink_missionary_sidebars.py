# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Point the Contacts sidebar's Missionaries link back at the fellow missionaries list.

`move_missionaries_to_directory` renamed the missionary record, and the rename pointed every link to
`Mit Contacts Missionaries` at `Mit Directory Missionaries`. Import the shipped Contacts, Directory and
Missionary sidebars again, so that Missionaries in Contacts opens the contact list.
"""

import os

import frappe
from frappe.modules.import_file import import_file_by_path

SIDEBARS = ("mit_contacts", "mit_directory", "mit_missionary")


def execute():
	for folder in SIDEBARS:
		path = frappe.get_app_path("missionsit", folder, "sidebar", folder, f"{folder}.json")
		if os.path.exists(path):
			import_file_by_path(path, force=True)
	frappe.clear_cache()
