# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for names that two missionaries share: each gets a record of its own with a series ID, one missionary
uses a name once, records from before keep their ID, and pages show the name and not the ID."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit import module_home as mh
from missionsit.api import portal, web

FUND = "Mit Stewardship Fund"
PAGE = "Mit Stewardship Donation Page"
TRIP = "Mit Trips"
# Each kind of record with a shared name, and what its ID starts with.
KINDS = {
	FUND: "FUND-",
	PAGE: "GPAGE-",
	TRIP: "TRIP-",
	"Mit Prayer Team": "PTEAM-",
	"Mit Correspondence Email Campaign": "ECAMP-",
	"Mit Correspondence Prayer Letter": "LTR-",
	"Mit Web App Campaign": "WCAMP-",
}
NAME = "Shared Name of Two"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


class TestSharedNames(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("shared_names")
		self.addCleanup(frappe.db.rollback, save_point="shared_names")
		self.a, self.b = (
			make({"doctype": "Mit Directory Missionaries", "missionary_name": f"Shared {key}"}).name
			for key in ("Apollos", "Barsabas")
		)

	def make_named(self, doctype: str, missionary: str | None, name: str = NAME, **values):
		return make(
			{
				"doctype": doctype,
				frappe.get_meta(doctype).title_field: name,
				"missionary": missionary,
				**values,
			}
		)

	def test_two_missionaries_share_a_name_and_one_uses_it_once(self):
		for doctype, prefix in KINDS.items():
			with self.subTest(doctype):
				first, second = self.make_named(doctype, self.a), self.make_named(doctype, self.b)
				self.assertTrue(first.name.startswith(prefix), first.name)
				self.assertNotEqual(first.name, second.name)
				self.assertEqual(first.get_title(), NAME)
				self.assertTrue(first.meta.show_title_field_in_link)
				self.assertRaises(frappe.ValidationError, self.make_named, doctype, self.a, f" {NAME} ")
				other = self.make_named(doctype, self.a, "Another Name of Two")
				other.set(other.meta.title_field, NAME)
				self.assertRaises(frappe.ValidationError, other.save)
				first.reload().save()

	def test_records_that_name_no_missionary_use_a_name_once(self):
		self.make_named(FUND, None)
		self.make_named(FUND, self.a)
		self.assertRaises(frappe.ValidationError, self.make_named, FUND, None)

	def test_a_record_from_before_keeps_its_id(self):
		old = frappe.get_doc({"doctype": FUND, "fund_name": NAME, "missionary": self.a})
		old.insert(set_name=NAME)
		old.reload()
		old.description = "Changed"
		old.save()
		self.assertEqual(old.name, NAME)
		self.assertNotEqual(self.make_named(FUND, self.b).name, NAME)

	def test_gift_pages_of_the_same_title_have_their_own_address(self):
		slugs = [self.make_named(PAGE, missionary).slug for missionary in (self.a, self.b)]
		self.assertEqual(slugs, ["shared-name-of-two", "shared-name-of-two-2"])

	def test_pages_show_the_name(self):
		fund, trip = self.make_named(FUND, self.a), self.make_named(TRIP, self.a)
		email = "shared-names@example.com"
		supporter = make(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "Shared Giver",
				"missionary": self.a,
				"email": email,
			}
		)
		gift = make(
			{
				"doctype": "Mit Stewardship Donation",
				"supporter": supporter.name,
				"missionary": self.a,
				"fund": fund.name,
				"trip": trip.name,
				"amount": 40,
				"donation_date": frappe.utils.today(),
			}
		)
		make(
			{
				"doctype": "Mit Trips Application",
				"trip": trip.name,
				"applicant_name": "Shared Giver",
				"email": email,
				"status": "Submitted",
				"application_date": frappe.utils.today(),
			}
		)
		bars = mh.sum_rows("Mit Stewardship Donation", "fund", "amount", {"name": gift.name})[0]
		self.assertEqual((bars[0]["label"], bars[0]["filters"]["fund"]), (NAME, fund.name))
		rows = mh.with_names([frappe._dict(fund=fund.name, trip=trip.name)], "fund", "trip")
		self.assertEqual(rows, [{"fund": NAME, "trip": NAME}])

		fields = {
			field["fieldname"]: field.get("value")
			for section in portal.get_record("Mit Stewardship Donation", gift.name)["sections"]
			for field in section["fields"]
		}
		self.assertEqual((fields["fund"], fields["missionary"]), (NAME, "Shared Apollos"))
		listed = portal.get_records("Mit Trips Application", search="Shared Giver")["rows"][0]
		self.assertNotIn(trip.name, [value for field, value in listed.items() if field != "name"])

		make(
			{"doctype": "User", "email": email, "first_name": "Shared", "send_welcome_email": 0, "roles": []}
		)
		frappe.set_user(email)
		self.addCleanup(frappe.set_user, "Administrator")
		found = web.get_portal()
		self.assertEqual(found["donations"][0].fund, NAME)
		self.assertEqual(found["applications"][0].trip_name, NAME)

	def test_a_gift_is_found_by_its_giver(self):
		gifts = [
			make(
				{
					"doctype": "Mit Stewardship Donation",
					"supporter": make(
						{"doctype": "Mit Contacts Supporter", "full_name": name, "missionary": self.a}
					).name,
					"missionary": self.a,
					"amount": 20,
					"donation_date": frappe.utils.today(),
				}
			).name
			for name in ("Searchable Phoebe", "Searchable Rufus")
		]

		def find(search: str) -> list[str]:
			return [
				row["name"] for row in portal.get_records("Mit Stewardship Donation", search=search)["rows"]
			]

		self.assertEqual(find("searchable phoebe"), gifts[:1])
		self.assertEqual(find(gifts[1]), gifts[1:])
		self.assertEqual(find("Nobody by this name"), [])

	def test_links_to_named_records_show_the_name(self):
		for doctype in (
			"Mit Trips Participant",
			"Mit Prayer Request",
			"Mit Marketplace Event",
			"Mit Marketplace Good",
			"Mit Marketplace Listing",
			"Mit Marketplace Need",
			"Mit Marketplace Provider",
			"Mit Marketplace Request",
			"Mit Tentmaker Job",
			"Mit Tentmaker Skills Services",
			"Mit Tentmaker Company",
			"Mit Tentmaker Contract",
			"Mit Tentmaker Resume",
			"Mit Deputation Schedule",
			"Mit Deputation Route Plan",
			"Mit Deputation Presentation",
			"Mit Deputation Material",
			"Mit Outreach Activity",
			"Mit Furlough Shipment",
			"Mit Missionary Household",
		):
			with self.subTest(doctype=doctype):
				meta = frappe.get_meta(doctype)
				self.assertTrue(meta.show_title_field_in_link and meta.has_field(meta.title_field))

	def test_a_member_sees_no_name_of_a_record_they_cannot_read(self):
		need = make(
			{
				"doctype": "Mit Marketplace Need",
				"need_title": "Shared Need",
				"missionary": self.a,
				"status": "Open",
			}
		)
		user = make(
			{
				"doctype": "User",
				"email": "shared-agency@example.com",
				"first_name": "Shared",
				"send_welcome_email": 0,
				"roles": [{"role": "Agency User"}],
			}
		).name
		self.addCleanup(frappe.set_user, "Administrator")
		for reader, shown in ((user, self.a), ("Administrator", "Shared Apollos")):
			frappe.set_user(reader)
			fields = {
				field["fieldname"]: field.get("value")
				for section in portal.get_record("Mit Marketplace Need", need.name)["sections"]
				for field in section["fields"]
			}
			self.assertEqual(fields["missionary"], shown, reader)

	def test_the_public_trip_board_names_the_trip(self):
		trip = self.make_named(
			TRIP,
			self.a,
			status="Open",
			visibility="Public",
			destination_country="Greece",
			start_date=frappe.utils.add_days(frappe.utils.today(), 40),
			end_date=frappe.utils.add_days(frappe.utils.today(), 50),
		)
		shown = {row["name"]: row["trip_name"] for row in web._upcoming_trips()}
		self.assertEqual(shown[trip.name], NAME)
