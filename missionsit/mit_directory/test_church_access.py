# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for who reads which churches: admins and approved missionaries read them all, everyone else reads
only the churches they belong to, and the public map gives a name and a pin. A verification is as closed as
its church, and nobody opens a church by naming it as their own."""

import json

import frappe
from frappe.permissions import add_user_permission
from frappe.tests import IntegrationTestCase

from missionsit.mit_deputation.doctype.mit_deputation_route_plan.mit_deputation_route_plan import (
	get_route_map,
)
from missionsit.mit_directory.api import get_church_profile, get_missionary_map, get_public_map_pins
from missionsit.patches import hide_private_churches_on_routes

CHURCH = "Mit Directory Church"
NOTE = "Mit Directory Church Note"
VERIFICATION = "Mit Directory Church Verification"
MISSIONARY = "Mit Directory Missionaries"
TENTMAKER = "Mit Directory Tentmakers"
PROJECT = "Mit Outreach Project"
ROUTE = "Mit Deputation Route Plan"
PIN = {"type": "Point", "coordinates": [10.5, 20.5]}


def make(doc: dict) -> str:
	return frappe.get_doc(doc).insert(ignore_permissions=True).name


def make_church(key: str, visibility: str = "Public", **fields) -> str:
	return make(
		{
			"doctype": CHURCH,
			"church_name": f"Access Test {key}",
			"status": "Active",
			"visibility": visibility,
			"email": f"office-{key}@example.com",
			"location": json.dumps(
				{"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": PIN}]}
			),
			"public_notes": [{"note": "Ask for the pastor at the side door."}],
			**fields,
		}
	)


def make_user(key: str, *roles: str) -> str:
	return make(
		{
			"doctype": "User",
			"email": f"access-{key}@example.com",
			"first_name": key,
			"send_welcome_email": 0,
			"roles": [{"role": role} for role in roles],
		}
	)


class TestChurchAccess(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.organization = make(
			{"doctype": "Mit Directory Organizations", "organization_name": "Access Test Agency"}
		)
		cls.own = make_church("own")
		cls.other = make_church("other")
		cls.private = make_church("private", "Private")
		cls.agency_church = make_church("agency", organization=cls.organization)
		cls.churches = [cls.own, cls.other, cls.private, cls.agency_church]

		cls.missionary = make_user("missionary", "Missionary")
		cls.approved = make_user("approved", "Missionary")
		for user, church in ((cls.missionary, cls.own), (cls.approved, None)):
			record = make(
				{
					"doctype": MISSIONARY,
					"missionary_name": user,
					"user": user,
					"sending_church": church,
				}
			)
			if user == cls.approved:
				make(
					{
						"doctype": "Mit Directory Access Request",
						"missionary": record,
						"status": "Approved",
						"reason": "Deputation",
					}
				)
		cls.tentmaker = make_user("tentmaker", "Tentmaker")
		cls.tentmaker_record = make(
			{
				"doctype": TENTMAKER,
				"tentmaker_name": "Access Tentmaker",
				"user": cls.tentmaker,
				"sending_church": cls.own,
			}
		)
		cls.church_account = make_user("church", "Church User")
		add_user_permission(CHURCH, cls.private, cls.church_account)
		cls.agency_account = make_user("agency", "Agency User")
		add_user_permission("Mit Directory Organizations", cls.organization, cls.agency_account)

		cls.readers = {
			make_user("admin", "Organization Admin"): cls.churches,
			cls.approved: cls.churches,
			cls.missionary: [cls.own],
			cls.tentmaker: [cls.own],
			cls.church_account: [cls.private],
			cls.agency_account: [cls.agency_church],
			# No church is named for these.
			make_user("church-unset", "Church User"): [],
			make_user("agency-unset", "Agency User"): [],
			make_user("trip-leader", "Trip Leader"): [],
			make_user("member-care", "Member Care"): [],
			make_user("member"): [],
		}

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def each_reader(self):
		for reader, churches in self.readers.items():
			with self.subTest(reader=reader):
				frappe.set_user(reader)
				yield churches

	def test_each_role_lists_and_opens_only_its_churches(self):
		for churches in self.each_reader():
			listed = frappe.get_list(CHURCH, filters={"name": ["in", self.churches]}, pluck="name")
			self.assertCountEqual(listed, churches)
			opened = [c for c in self.churches if frappe.has_permission(CHURCH, "read", c)]
			self.assertCountEqual(opened, churches)
			# The rows of a child table are read on their own too.
			notes = frappe.get_list(
				NOTE, parent_doctype=CHURCH, filters={"parent": ["in", self.churches]}, pluck="parent"
			)
			self.assertCountEqual(notes, churches)

	def test_profile_feed_follows_the_same_rule(self):
		for churches in self.each_reader():
			for church in self.churches:
				if church in churches:
					self.assertEqual(get_church_profile(church)["name"], church)
				else:
					self.assertRaises(frappe.PermissionError, get_church_profile, church)

	def test_the_full_map_is_for_admins_and_approved_missionaries(self):
		for churches in self.each_reader():
			if churches != self.churches:
				self.assertRaises(frappe.PermissionError, get_missionary_map)

	def test_public_map_gives_only_a_name_and_a_pin(self):
		frappe.set_user("Guest")
		pins = [p for p in get_public_map_pins()["churches"] if p["name"].startswith("Access Test")]
		self.assertCountEqual(
			[p["name"] for p in pins], ["Access Test own", "Access Test other", "Access Test agency"]
		)
		self.assertEqual({key for pin in pins for key in pin}, {"name", "lat", "lng"})

	def test_a_route_tells_no_more_of_a_church_than_the_directory(self):
		frappe.db.set_value(CHURCH, {"name": ["in", self.churches]}, {"city": "Access Town", "country": None})

		def get_stops(route) -> list[tuple]:
			"""The place each stop keeps, and the place, pin and name on the map."""
			on_map = get_route_map(route.name)["stops"]
			return [
				(stop.place, shown["place"], shown["lat"], shown["title"])
				for stop, shown in zip(route.stops, on_map, strict=True)
			]

		def make_route(user: str):
			"""A plan of *user*, who types the IDs of their own church, a public one and a private one."""
			frappe.set_user(user)
			stops = [{"church": church} for church in (self.own, self.other, self.private)]
			return frappe.get_doc({"doctype": ROUTE, "route_name": "Access Route", "stops": stops}).insert()

		full = [
			("Access Town", "Access Town", 20.5, f"Access Test {key}") for key in ("own", "other", "private")
		]
		self.assertEqual(get_stops(make_route(self.approved)), full)
		route = make_route(self.missionary)
		known = [full[0], (None, None, 20.5, "Access Test other"), (None, None, None, self.private)]
		self.assertEqual(get_stops(route), known)
		self.assertFalse(route.stops[2].miles_from_previous)

		# An admin sees every church on the map, but the plan still keeps only what its missionary may read.
		frappe.set_user("Administrator")
		route.reload()
		route.save()
		self.assertEqual([stop.place for stop in route.stops], ["Access Town", None, None])
		self.assertEqual([stop["place"] for stop in get_route_map(route.name)["stops"]], ["Access Town"] * 3)

		# A plan from before keeps the towns until the patch.
		for stop in route.stops:
			stop.db_set("place", "Access Town")
		hide_private_churches_on_routes.execute()
		route.reload()
		self.assertEqual([stop.place for stop in route.stops], ["Access Town", None, None])

	def test_who_changes_a_church(self):
		for user, church, can_write in (
			(self.church_account, self.private, True),
			(self.agency_account, self.agency_church, True),
			(self.tentmaker, self.own, False),
		):
			with self.subTest(user=user):
				self.assertEqual(bool(frappe.has_permission(CHURCH, "write", church, user=user)), can_write)

	def test_verifications_follow_the_church(self):
		made = {
			church: make(
				{
					"doctype": VERIFICATION,
					"church": church,
					"verified_on": "2026-12-01 10:00:00",
					"verified_by": "Administrator",
					"outcome": "Confirmed Active",
				}
			)
			for church in self.churches
		}
		for churches in self.each_reader():
			names = ["in", list(made.values())]
			self.assertCountEqual(
				frappe.get_list(VERIFICATION, filters={"name": names}, pluck="church"),
				churches,
			)
			for church, verification in made.items():
				self.assertEqual(
					bool(frappe.has_permission(VERIFICATION, "read", verification)), church in churches
				)

	def test_nobody_opens_a_church_by_naming_it_as_their_own(self):
		record = frappe.db.get_value(MISSIONARY, {"user": self.missionary})
		for user, doctype, name in (
			(self.tentmaker, TENTMAKER, self.tentmaker_record),
			(self.missionary, MISSIONARY, record),
		):
			with self.subTest(user=user):
				frappe.set_user(user)
				doc = frappe.get_doc(doctype, name)
				doc.save()
				doc.sending_church = self.other
				self.assertRaises(frappe.PermissionError, doc.save)

		plant = {"doctype": PROJECT, "project_name": "Access Plant", "missionary": record}
		frappe.set_user(self.missionary)
		project = frappe.get_doc({**plant, "project_type": "Church Plant", "church": self.other})
		self.assertRaises(frappe.PermissionError, project.insert)
		frappe.get_doc({**plant, "project_type": "Church Plant", "church": self.own}).insert()

		frappe.set_user(self.approved)
		doc = frappe.get_doc(MISSIONARY, {"user": self.approved})
		doc.sending_church = self.other
		doc.save()
		self.assertEqual(doc.sending_church, self.other)
