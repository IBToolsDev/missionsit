# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Contacts lists added beside the kinds of contact: the people on them reach All Contacts, a
household holds only the missionary's own contacts once, references, gifts, staff and guests keep their
dates in order, the Contacts home warns about them, and the menu keeps its groups."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from missionsit.mit_contacts.all_contacts import ALL
from missionsit.mit_contacts.page.contacts import contacts as home
from missionsit.mit_deputation.test_deputation_log import make, make_missionary

PEOPLE = (
	"Mit Contacts Home Team",
	"Mit Contacts Reference",
	"Mit Contacts Household Staff",
	"Mit Contacts Guest",
)


def contact(missionary: str, name: str, doctype: str = "Mit Contacts Friends") -> str:
	"""The All Contacts row of a new contact *name* of *missionary*."""
	record = make({"doctype": doctype, "contact_name": name, "missionary": missionary})
	return frappe.db.get_value(ALL, {"contact_doctype": doctype, "contact": record.name})


class TestContactsRecords(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_people_on_the_new_lists_reach_all_contacts(self):
		_, missionary = make_missionary("contacts-people")
		for doctype in PEOPLE:
			self.assertTrue(contact(missionary, f"People {doctype}", doctype), doctype)

	def test_household_holds_only_own_contacts_once(self):
		_, missionary = make_missionary("contacts-household")
		_, other = make_missionary("contacts-household-other")
		mother, father = contact(missionary, "Household Mother"), contact(missionary, "Household Father")
		theirs = contact(other, "Household Theirs")
		household = {"doctype": "Mit Contacts Household", "missionary": missionary}
		make({**household, "household_name": "First", "members": [{"member": mother}, {"member": father}]})
		for members in ([{"member": theirs}], [{"member": mother}], [{"member": father}, {"member": father}]):
			with self.assertRaises(frappe.ValidationError):
				make({**household, "household_name": "Second", "members": members})

	def test_reference_received_on_marks_it_received(self):
		_, missionary = make_missionary("contacts-reference")
		reference = make(
			{
				"doctype": "Mit Contacts Reference",
				"missionary": missionary,
				"contact_name": "Reference Elder",
				"status": "Requested",
				"received_on": today(),
			}
		)
		self.assertEqual(reference.status, "Received")

	def test_gift_thanked_on_and_giver(self):
		_, missionary = make_missionary("contacts-gift")
		_, other = make_missionary("contacts-gift-other")
		gift = {"doctype": "Mit Contacts Gift in Kind", "missionary": missionary, "gift": "Care package"}
		thanked = make({**gift, "giver": contact(missionary, "Gift Giver"), "is_thanked": 1})
		self.assertEqual(getdate(thanked.thanked_on), getdate(today()))
		self.assertEqual(thanked.giver_name, "Gift Giver")
		with self.assertRaises(frappe.ValidationError):
			make({**gift, "giver": contact(other, "Gift Theirs")})

	def test_household_and_gift_follow_a_contact(self):
		_, missionary = make_missionary("contacts-follow")
		friend = make({"doctype": "Mit Contacts Friends", "contact_name": "Vera", "missionary": missionary})
		row = frappe.db.get_value(ALL, {"contact": friend.name})
		stays = contact(missionary, "Follow Stays")
		household = make(
			{
				"doctype": "Mit Contacts Household",
				"missionary": missionary,
				"household_name": "Follow",
				"members": [{"member": row}, {"member": stays}],
			}
		)
		gift = {"doctype": "Mit Contacts Gift in Kind", "missionary": missionary, "giver": row}
		bread, typed = (
			make({**gift, "gift": "Bread"}),
			make({**gift, "gift": "Fish", "giver_name": "The boy"}),
		)
		friend.contact_name = "Vera Follow"
		friend.save()
		for doc in (household, bread, typed):
			doc.reload()
		self.assertEqual([r.member_name for r in household.members], ["Vera Follow", "Follow Stays"])
		self.assertEqual((bread.giver_name, typed.giver_name), ("Vera Follow", "The boy"))

		friend.delete()
		for doc in (household, bread, typed):
			doc.reload()
			doc.save()
		self.assertEqual([r.member for r in household.members], [stays])
		self.assertEqual((bread.giver, bread.giver_name), (None, "Vera Follow"))
		home.mark_gift_thanked(bread.name)
		self.assertTrue(frappe.db.get_value(bread.doctype, bread.name, "is_thanked"))

	def test_staff_and_guests_keep_their_dates_in_order(self):
		_, missionary = make_missionary("contacts-dates")
		staff = make(
			{
				"doctype": "Mit Contacts Household Staff",
				"missionary": missionary,
				"contact_name": "Staff Cook",
				"start_date": add_days(today(), -100),
				"end_date": add_days(today(), -1),
			}
		)
		self.assertEqual(staff.status, "Former")
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": "Mit Contacts Guest",
					"missionary": missionary,
					"contact_name": "Guest Backwards",
					"arrival_date": today(),
					"departure_date": add_days(today(), -1),
				}
			)

	def test_home_warns_about_references_gifts_and_guests(self):
		user, missionary = make_missionary("contacts-home")
		make(
			{
				"doctype": "Mit Contacts Reference",
				"missionary": missionary,
				"contact_name": "Home Reference",
				"status": "Requested",
				"due_date": add_days(today(), 3),
			}
		)
		make({"doctype": "Mit Contacts Gift in Kind", "missionary": missionary, "gift": "Home gift"})
		make(
			{
				"doctype": "Mit Contacts Guest",
				"missionary": missionary,
				"contact_name": "Home Guest",
				"arrival_date": add_days(today(), 5),
			}
		)
		frappe.set_user(user)
		counts = {row["doctype"]: row["count"] for row in home.get_attention() if row}
		for doctype in ("Mit Contacts Reference", "Mit Contacts Gift in Kind", "Mit Contacts Guest"):
			self.assertEqual(counts.get(doctype), 1, doctype)

	def test_menu_keeps_all_contacts_apart_and_three_groups(self):
		items = frappe.get_doc("Sidebar", "Contacts").items
		self.assertEqual([item.type for item in items[:4]], ["Link", "Spacer", "Link", "Spacer"])
		self.assertEqual(items[2].link_to, ALL)
		self.assertEqual(
			[item.label for item in items if item.type == "Section Break"],
			["Support", "Ministry", "Personal"],
		)
		lists = [item for item in items if item.type == "Link" and item.link_type == "DocType"]
		self.assertEqual(len(lists), 16)
		self.assertTrue(all(item.child for item in lists if item.link_to != ALL))

	def test_home_lists_the_new_lists_and_marks_a_gift_thanked(self):
		user, missionary = make_missionary("contacts-sections")
		gift = make(
			{"doctype": "Mit Contacts Gift in Kind", "missionary": missionary, "gift": "Section gift"}
		)
		make({"doctype": "Mit Contacts Home Team", "missionary": missionary, "contact_name": "Section Rep"})
		make(
			{
				"doctype": "Mit Contacts Guest",
				"missionary": missionary,
				"contact_name": "Section Guest",
				"arrival_date": add_days(today(), 10),
			}
		)
		frappe.set_user(user)
		page = home.get_home()
		self.assertLessEqual(len(page["actions"]), 3)
		sections = {s["key"]: s for s in page["sections"] if s}
		self.assertNotIn("staff", sections)
		for key, title in (
			("gifts", "Section gift"),
			("home_team", "Section Rep"),
			("guests", "Section Guest"),
		):
			self.assertEqual([r["title"] for r in sections[key]["rows"]], [title], key)
		self.assertEqual(sections["references"]["rows"], [])
		home.mark_gift_thanked(gift.name)
		self.assertEqual(frappe.db.get_value("Mit Contacts Gift in Kind", gift.name, "is_thanked"), 1)
