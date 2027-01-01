# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class MitWebAppMissionaryProfilePage(Document):
	"""A missionary's public page. The missionary changes it, also when an admin made it. Visitors read the
	published ones in the web app, which does not use the desk's permissions."""
