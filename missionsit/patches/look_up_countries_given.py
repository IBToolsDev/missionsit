# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Look up again the countries that visitors gave with a church or a Marketplace listing.

The web app kept a country that it did not know, such as North Korea or England, as "Country given: ..." in the
review notes, and the record got the site's own country. Where a record still has that one or none, set the
country the visitor gave, and make a church in a restricted country Private. A name that is still not known
leaves the country empty, for the reviewer to set. A church made from such a name keeps its country, so it is
printed: a person has to check it.

A site may also have added a Country record of its own for such a name. Make the churches there Private too.
"""

import re

import frappe

from missionsit.countries import find_country, get_countries, get_standard_name
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import RESTRICTED_COUNTRIES

CHURCH = "Mit Directory Church"
SUBMISSION = "Mit Directory Church Submission"
LISTING = "Mit Marketplace Listing"
# The note in English and in Spanish, as the visitor's language wrote it.
GIVEN = re.compile(r"^(?:Country given|País indicado): (.+)$", re.MULTILINE)


def execute():
	own_country = frappe.db.get_default("country")
	countries = get_countries()
	for doctype in (LISTING, SUBMISSION):
		for row in frappe.get_all(
			doctype, filters={"review_notes": ["is", "set"]}, fields=["name", "country", "review_notes"]
		):
			given = GIVEN.search(row.review_notes)
			if not given or (row.country and row.country != own_country):
				continue
			country = find_country(given.group(1), countries)
			frappe.db.set_value(doctype, row.name, "country", country or "", update_modified=False)
			if doctype == SUBMISSION:
				correct_church(row.name, country, own_country, given.group(1))
	names = frappe.get_all("Country", pluck="name")
	restricted = [name for name in names if get_standard_name(name) in RESTRICTED_COUNTRIES]
	frappe.db.set_value(
		CHURCH, {"country": ["in", restricted]}, "visibility", "Private", update_modified=False
	)


def correct_church(submission: str, country: str | None, own_country: str | None, given: str) -> None:
	church = frappe.db.get_value(
		CHURCH, frappe.db.get_value(SUBMISSION, submission, "church"), ["name", "country"], as_dict=True
	)
	if not church or (church.country and church.country != own_country):
		return
	if not country:
		print(f"Check the country of {CHURCH} {church.name}: the visitor gave {given}.")
		return
	values = {"country": country}
	if get_standard_name(country) in RESTRICTED_COUNTRIES:
		values["visibility"] = "Private"
	frappe.db.set_value(CHURCH, church.name, values, update_modified=False)
