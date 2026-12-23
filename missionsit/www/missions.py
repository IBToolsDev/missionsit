# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Serves the public web app built from /frontend. missions.html is written by `yarn build`."""

import frappe
from frappe.translate import get_parent_language, get_translations_from_apps, get_user_translations

no_cache = 1


def get_context(context):
	csrf_token = frappe.sessions.get_csrf_token()
	# The token has to be stored now: the page is not cached, and the app posts with it.
	frappe.db.commit()
	context.lang = frappe.local.lang
	context.page = get_page_tags(frappe.form_dict.get("app_path"))
	context.boot = {
		"csrf_token": csrf_token,
		"site_name": frappe.local.site,
		"lang": frappe.local.lang,
		"translations": get_messages(frappe.local.lang),
	}
	return context


def get_page_tags(path: str | None) -> dict:
	"""The title and summary of the mission's own page at *path*, for search engines and link previews. The
	app itself shows the page."""
	route = {"route": (path or "").strip("/"), "is_published": 1}
	return frappe.db.get_value("Mit Web App Page", route, ["page_title", "summary"], as_dict=True) or {}


def get_messages(lang: str) -> dict[str, str]:
	"""missionsit's messages in *lang*, with the site's own Translation records on top.

	Frappe's own messages are left out: in most languages they come to more than half a
	megabyte, and the web app uses few of them."""
	messages = get_translations_from_apps(lang, ["missionsit"])
	if parent := get_parent_language(lang):
		messages.update(get_user_translations(parent))
	messages.update(get_user_translations(lang))
	return messages
