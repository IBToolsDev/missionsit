# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Where an account lands after it signs in: the desk for a desk account, the web app's member portal for
a website account."""

import frappe


def has_desk() -> bool:
	"""Whether the signed-in account has a desk (hooks.add_to_apps_screen)."""
	return frappe.db.get_value("User", frappe.session.user, "user_type") == "System User"


def get_website_user_home_page(user: str) -> str | None:
	"""The member portal, for a website account. A guest and a desk account keep the home page that they have;
	Frappe asks for them too, and only the last app's hook, so the question goes on to the app before."""
	if user != "Guest" and frappe.db.get_value("User", user, "user_type") == "Website User":
		return "missions/portal"
	others = [p for p in frappe.get_hooks("get_website_user_home_page") if not p.startswith("missionsit.")]
	return frappe.get_attr(others[-1])(user) if others else None
