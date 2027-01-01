# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Member Portal's module Homes and filtered lists: the same figures as the desk, for the same
reader, and nothing that only the desk can do for an account without it."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit import module_home as mh
from missionsit.api import portal
from missionsit.mit_overview.page.overview import overview
from missionsit.mit_trips.page.trips import trips

CHURCH = "Mit Directory Church"
MISSIONARY = "Mit Directory Missionaries"
TRIP = "Mit Trips"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_user(key: str, *roles: str) -> str:
	return make(
		{
			"doctype": "User",
			"email": f"portal-{key}@example.com",
			"first_name": key,
			"send_welcome_email": 0,
			"roles": [{"role": role} for role in roles],
		}
	).name


def get_filters(value):
	"""Every (DocType, filters) that a Home's payload opens a list with."""
	if isinstance(value, dict):
		doctype = value.get("doctype") or value.get("document_type")
		if doctype and value.get("filters"):
			yield doctype, value["filters"]
		for part in value.values():
			yield from get_filters(part)
	elif isinstance(value, list):
		for part in value:
			yield from get_filters(part)


def has_key(value, *keys: str) -> bool:
	if isinstance(value, dict):
		return any(key in value for key in keys) or any(has_key(part, *keys) for part in value.values())
	return isinstance(value, list) and any(has_key(part, *keys) for part in value)


class TestMemberPortal(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("member_portal")
		self.addCleanup(self.put_back)
		self.missionary = make_user("missionary", "Missionary")
		self.record = make(
			{"doctype": MISSIONARY, "missionary_name": "Portal Tester", "user": self.missionary}
		).name

	def put_back(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="member_portal")

	def make_trip(self, name: str, status: str = "Planning", missionary: str | None = None):
		return make(
			{
				"doctype": TRIP,
				"trip_name": name,
				"status": status,
				"missionary": missionary or self.record,
				"start_date": frappe.utils.add_days(frappe.utils.today(), 40),
				"end_date": frappe.utils.add_days(frappe.utils.today(), 50),
			}
		)

	def test_lists_overview_first_and_the_web_app(self):
		frappe.set_user(self.missionary)
		modules = portal.get_modules()
		self.assertEqual(modules[0]["slug"], "overview")
		self.assertIn("web-app", [m["slug"] for m in modules])
		trips_menu = next(m for m in modules if m["slug"] == "trips")
		self.assertTrue(all(d["section"] and d["icon"] for d in trips_menu["doctypes"]))

	def test_every_home_opens_and_its_lists_take_its_filters(self):
		for user in ("Administrator", self.missionary):
			frappe.set_user(user)
			for module in portal.get_modules():
				with self.subTest(user=user, module=module["slug"]):
					home = frappe.parse_json(frappe.as_json(portal.get_home(module["slug"])))
					asked = [*get_filters(home), *((d["doctype"], d["filters"]) for d in module["doctypes"])]
					for doctype, filters in asked:
						if doctype in home["lists"]:
							conditions, shown = portal._list_filters(
								frappe.get_meta(doctype), frappe.as_json(filters)
							)
							self.assertEqual(len(conditions), len(shown))

	def test_home_has_the_figures_of_the_desk(self):
		self.make_trip("Portal Trip")
		frappe.set_user(self.missionary)
		home, desk = portal.get_home("trips"), trips.get_home()
		self.assertEqual(home["stats"], desk["stats"])
		self.assertEqual(home["links"], desk["links"])
		self.assertIn(TRIP, home["lists"])
		dashboard = portal.get_home("overview")
		self.assertEqual(dashboard["cards"], overview.get_dashboard()["cards"])

	def test_account_without_the_desk_gets_nothing_that_changes_a_record(self):
		user = make_user("church", "Church User")
		church = make({"doctype": CHURCH, "church_name": "Portal Chapel", "status": "Active"}).name
		make({"doctype": "User Permission", "user": user, "allow": CHURCH, "for_value": church})
		frappe.set_user(user)
		slugs = [m["slug"] for m in portal.get_modules()]
		self.assertIn("directory", slugs)
		for slug in slugs:
			with self.subTest(module=slug):
				home = portal.get_home(slug)
				self.assertFalse(has_key(home["sections"], "action", "method"))
				for link in [*home["actions"], *(link for link in home["links"] if link["can_create"])]:
					is_plain = link.get("url") or link.get("copy")
					self.assertTrue(is_plain or frappe.has_permission(link["doctype"], "create"))
				self.assertFalse([link for link in home["links"] if link["single"]])
				self.assertLessEqual(portal._doctypes_in({**home, "lists": None}), set(home["lists"]))
		self.assertFalse(frappe.flags.only_readable_names)

	def test_a_module_opens_only_with_lists_of_its_own(self):
		frappe.set_user(make_user("finance", "Finance Manager"))
		slugs = {m["slug"] for m in portal.get_modules()}
		self.assertIn("stewardship", slugs)
		self.assertNotIn("deputation", slugs)

	def test_account_without_the_desk_sees_only_names_it_may_read(self):
		hidden = make({"doctype": CHURCH, "church_name": "Hidden Chapel", "status": "Active"}).name
		own = make({"doctype": CHURCH, "church_name": "Own Chapel", "status": "Active"}).name
		user = make_user("agency", "Church User")
		make({"doctype": "User Permission", "user": user, "allow": CHURCH, "for_value": own})
		frappe.set_user(user)
		frappe.flags.only_readable_names = True
		try:
			self.assertEqual(mh.titles(CHURCH, "church_name", [hidden, own]), {own: "Own Chapel"})
		finally:
			frappe.flags.only_readable_names = False
		self.assertIn(hidden, mh.titles(CHURCH, "church_name", [hidden]))

	def test_home_is_refused_to_guests_and_where_nothing_is_readable(self):
		for user, module in (
			("Guest", "trips"),
			(make_user("member"), "trips"),
			(make_user("church-2", "Church User"), "stewardship"),
			("Administrator", "no-such-module"),
		):
			frappe.set_user(user)
			with self.subTest(user=user), self.assertRaises(frappe.PermissionError):
				portal.get_home(module)
			frappe.set_user("Administrator")

	def test_list_is_filtered_counted_and_says_by_what(self):
		self.make_trip("Portal Open", "Open")
		self.make_trip("Portal Planning")
		frappe.set_user(self.missionary)
		every = portal.get_records(TRIP)
		self.assertEqual((every["total"], every["filters"]), (2, []))
		found = portal.get_records(TRIP, filters='{"status": ["in", ["Open", "Full"]]}')
		self.assertEqual([row["trip_name"] for row in found["rows"]], ["Portal Open"])
		self.assertEqual(found["total"], 1)
		self.assertEqual(found["filters"], [{"label": "Status", "text": "Open, Full"}])
		self.assertIsNone(portal.get_records(TRIP, start=20)["total"])
		named = portal.get_records(TRIP, filters={"missionary": self.record})
		self.assertEqual(named["filters"][0]["text"], "Portal Tester")

	def test_a_filter_shows_no_more_than_the_reader_may_read(self):
		other = make({"doctype": MISSIONARY, "missionary_name": "Someone Else"}).name
		self.make_trip("Not Mine", missionary=other)
		frappe.set_user(self.missionary)
		self.assertEqual(portal.get_records(TRIP, filters={"missionary": other})["total"], 0)
		for doctype, filters in (
			(TRIP, {"no_such_field": 1}),
			(TRIP, {"status": ["descendants of", "x"]}),
			(TRIP, {"status": {"a": 1}}),
		):
			with self.subTest(filters=filters), self.assertRaises(frappe.PermissionError):
				portal.get_records(doctype, filters=filters)
		with self.assertRaises(frappe.PermissionError):
			portal.get_records("User")
		frappe.set_user("Administrator")
		# Member Care does not read who is verified (permission level 1).
		frappe.set_user(make_user("care", "Member Care"))
		with self.assertRaises(frappe.PermissionError):
			portal.get_records(MISSIONARY, filters={"is_verified": 1})

	def test_count_is_the_number_of_readable_records(self):
		for index in range(3):
			self.make_trip(f"Portal Count {index}", "Open")
		for user in ("Administrator", self.missionary):
			frappe.set_user(user)
			for filters in (
				{},
				{"status": "Open"},
				{"status": ["in", ["Open", "Planning"]]},
				{"status": "None"},
			):
				expected = len(frappe.get_list(TRIP, filters=filters, pluck="name", limit_page_length=0))
				self.assertEqual(mh.count(TRIP, filters), expected)

	def test_overview_opens_for_an_account_that_reads_few_of_its_lists(self):
		frappe.set_user(make_user("tentmaker", "Tentmaker"))
		cards = overview.get_dashboard()["cards"]
		self.assertTrue(all(mh.can_read(card["document_type"]) for card in cards))
