# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The Nations lists of the Prayer Wall: People Groups, Countries and Prayer Days.

They are shared like the Directory's lists: every missionary reads them and may add to them, and each
changes only what they added. Persecuted Church is not one of them: it is kept to its own missionary
(missionsit.missionary_scope), so a believer under pressure is never shown to anyone else.
"""

import frappe
from frappe import _
from frappe.utils import getdate

MISSIONARY = "Mit Directory Missionaries"


def check_percent(doc, field: str = "percent_evangelical") -> None:
	"""Refuse a percentage in *field* below 0 or over 100."""
	if not 0 <= (doc.get(field) or 0) <= 100:
		frappe.throw(_("{0} must be from 0 to 100.").format(_(doc.meta.get_label(field))))


def get_next_day(prayer_date, repeats_yearly: bool, after=None):
	"""The next date a prayer day falls on, from *after* (today) on; None for a day that is past."""
	day, after = getdate(prayer_date), getdate(after)
	if not repeats_yearly:
		return day if day >= after else None
	for year in (after.year, after.year + 1):
		try:
			next_day = day.replace(year=year)
		except ValueError:  # 29 February in a year that has none
			next_day = day.replace(year=year, day=28)
		if next_day >= after:
			return next_day
	return None


def get_missionaries_in(country: str) -> list:
	"""The missionaries the reader can see whose field is *country*."""
	return frappe.get_list(
		MISSIONARY,
		filters={"field_country": country},
		fields=["name", "missionary_name", "status"],
		order_by="missionary_name asc",
	)
