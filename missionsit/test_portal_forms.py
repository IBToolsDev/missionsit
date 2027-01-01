# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Member Portal's forms: what a member may read and change there, and no more than on the
desk."""

import re
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api import portal, portal_forms
from missionsit.mit_configs.editor.api import preview
from missionsit.test_member_portal import CHURCH, MISSIONARY, TRIP, make, make_user
from missionsit.test_tentmaker_scope import serve

SUPPORTER = "Mit Contacts Supporter"
PARTICIPANT = "Mit Trips Participant"
LETTER = "Mit Correspondence Prayer Letter"


class TestPortalForms(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("portal_forms")
		self.addCleanup(self.put_back)
		self.missionary = make_user("form", "Missionary")
		self.record = make(
			{"doctype": MISSIONARY, "missionary_name": "Form Tester", "user": self.missionary}
		).name

	def put_back(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="portal_forms")

	def make_trip(self, **values):
		return make(
			{
				"doctype": TRIP,
				"trip_name": "Form Trip",
				"missionary": self.record,
				"start_date": frappe.utils.add_days(frappe.utils.today(), 40),
				"end_date": frappe.utils.add_days(frappe.utils.today(), 50),
				**values,
			}
		)

	def test_form_has_the_tabs_rules_and_names_of_the_desk(self):
		trip = self.make_trip()
		frappe.set_user(self.missionary)
		form = portal_forms.get_form(TRIP, trip.name)
		meta = frappe.get_meta(TRIP)
		tabs = [df["fieldname"] for df in form["fields"] if df["fieldtype"] == "Tab Break"]
		self.assertEqual(tabs, [df.fieldname for df in meta.fields if df.fieldtype == "Tab Break"])
		self.assertEqual(form["title"], "Form Trip")
		self.assertEqual(form["titles"][MISSIONARY], {self.record: "Form Tester"})
		self.assertTrue(form["can"]["write"])
		self.assertEqual(form["doc"]["modified"], str(trip.modified))

	def test_every_new_form_opens(self):
		for user in ("Administrator", self.missionary):
			frappe.set_user(user)
			for doctype in portal_forms.get_session()["can_create"]:
				if portal._is_listed(doctype, portal._app_modules()) and frappe.has_permission(
					doctype, "read"
				):
					with self.subTest(user=user, doctype=doctype):
						form = frappe.parse_json(frappe.as_json(portal_forms.get_form(doctype)))
						self.assertIsNone(form["name"])
						self.assertTrue(form["fields"])

	def test_add_change_and_copy(self):
		frappe.set_user(self.missionary)
		start = portal_forms.get_form(SUPPORTER, values={"missionary": self.record, "no_such_field": 1})
		self.assertEqual(start["doc"]["missionary"], self.record)
		self.assertNotIn("no_such_field", start["doc"])
		made = portal_forms.save(
			SUPPORTER, {"first_name": "Lydia", "full_name": "Lydia Form", "missionary": self.record}
		)
		self.assertTrue(made["name"])
		changed = portal_forms.save(
			SUPPORTER, '{"email": "lydia-form@example.com"}', made["name"], made["doc"]["modified"]
		)
		self.assertEqual(changed["doc"]["email"], "lydia-form@example.com")
		self.assertEqual(changed["title"], made["title"])
		copy = portal_forms.get_form(SUPPORTER, copy_of=made["name"])
		self.assertIsNone(copy["name"])
		self.assertEqual(copy["doc"]["missionary"], self.record)

	def test_rows_are_kept_changed_added_and_removed(self):
		trip = self.make_trip(itinerary=[{"place": "One"}, {"place": "Two"}])
		first, second = (row.name for row in trip.itinerary)
		frappe.set_user(self.missionary)
		rows = [{"name": second, "place": "Two B"}, {"name": "new-1", "place": "Three"}]
		saved = portal_forms.save(TRIP, {"itinerary": rows}, trip.name)["doc"]["itinerary"]
		self.assertEqual([(row["idx"], row["place"]) for row in saved], [(1, "Two B"), (2, "Three")])
		self.assertEqual(saved[0]["name"], second)
		self.assertFalse(frappe.db.exists("Mit Trips Itinerary Stop", first))

	def test_a_save_over_someone_elses_is_refused(self):
		trip = self.make_trip()
		seen = str(trip.modified)
		frappe.db.set_value(TRIP, trip.name, "trip_name", "Renamed Meanwhile")
		frappe.set_user(self.missionary)
		with self.assertRaises(frappe.TimestampMismatchError):
			portal_forms.save(TRIP, {"trip_name": "Mine"}, trip.name, seen)

	def test_only_what_the_member_may_change(self):
		other = make({"doctype": MISSIONARY, "missionary_name": "Someone Else"}).name
		not_mine = self.make_trip(missionary=other).name
		frappe.set_user(self.missionary)
		for call in (
			lambda: portal_forms.get_form(TRIP, not_mine),
			lambda: portal_forms.get_form(TRIP, copy_of=not_mine),
			lambda: portal_forms.get_related(TRIP, not_mine),
			lambda: portal_forms.save(TRIP, {"trip_name": "Mine"}, not_mine),
			lambda: portal_forms.save(TRIP, {"trip_name": "Theirs", "missionary": other}),
			lambda: portal_forms.get_form("User", self.missionary),
			lambda: portal_forms.save("Mit Configs Settings", {}),
		):
			with self.assertRaises(frappe.PermissionError):
				call()
		frappe.set_user("Guest")
		for call in (portal_forms.get_session, lambda: portal_forms.get_form(TRIP)):
			with self.assertRaises(frappe.PermissionError):
				call()

	def test_fields_above_the_members_level(self):
		frappe.set_user(self.missionary)
		form = portal_forms.get_form(MISSIONARY, self.record)
		verified = next(df for df in form["fields"] if df["fieldname"] == "is_verified")
		self.assertEqual(verified["read_only"], 1)
		if form["can"]["write"]:
			portal_forms.save(MISSIONARY, {"is_verified": 1}, self.record)
			self.assertFalse(frappe.db.get_value(MISSIONARY, self.record, "is_verified"))

		frappe.set_user("Administrator")
		care = make_user("care-form", "Member Care")
		serve(care, self.record)
		frappe.set_user(care)
		form = portal_forms.get_form(MISSIONARY, self.record)
		self.assertNotIn("is_verified", [df["fieldname"] for df in form["fields"]])
		self.assertNotIn("is_verified", form["doc"])

	def test_keys_of_emailed_links_are_never_sent(self):
		trip = self.make_trip()
		person = make({"doctype": PARTICIPANT, "trip": trip.name, "full_name": "Form Guest"})
		form = portal_forms.get_form(PARTICIPANT, person.name)
		self.assertNotIn("feedback_key", form["doc"])
		key = frappe.db.get_value(PARTICIPANT, person.name, "feedback_key")
		portal_forms.save(PARTICIPANT, {"feedback_key": "mine"}, person.name)
		self.assertEqual(frappe.db.get_value(PARTICIPANT, person.name, "feedback_key"), key)

	def test_related_records_files_and_comments(self):
		trip = self.make_trip()
		make({"doctype": PARTICIPANT, "trip": trip.name, "full_name": "Form Guest"})
		trip.add_comment("Comment", "Bring the passports")
		frappe.set_user(self.missionary)
		related = portal_forms.get_related(TRIP, trip.name)
		links = [link for group in related["connections"] for link in group["links"]]
		found = next(link for link in links if link["doctype"] == PARTICIPANT)
		self.assertEqual((found["count"], found["filters"]), (1, {"trip": trip.name}))
		for link in links:
			self.assertEqual(
				portal.get_records(link["doctype"], filters=link["filters"])["total"], link["count"]
			)
		self.assertIn("passports", related["comments"][0]["content"])

	def test_the_portal_has_every_call_of_the_desks_form_scripts(self):
		"""The portal runs the desk's form scripts through form/deskScripts.js, which has only the calls they use."""
		app = Path(frappe.get_app_path("missionsit"))
		form = app / "frontend/src/form"
		layer = (form / "deskScripts.js").read_text() + (form / "letterEditor.js").read_text()
		editor = [app / "public/js/letter_editor.js", app / "public/js/letter_editor.bundle.js"]
		# The editor's loader looks for these only to hide the desk's own sidebars.
		of_the_desk = {"router", "router.on", "get_route", "app", "ui.toolbar", "sidebar"}
		scripts = [app / "public/js/reader_photos.js", *editor]
		for path in app.glob("mit_*/doctype/*/*.js"):
			is_apart = path.stem in ("mit_trips_map", "mit_deputation_church_map")
			if path.stem == path.parent.name and not is_apart and not path.stem.endswith("_settings"):
				scripts.append(path)
		self.assertGreater(len(scripts), 30)
		for path in scripts:
			text = re.sub(r"(?m)^\s*//.*$", "", path.read_text())
			own = set(re.findall(r"\bfrm\.(\w+) = ", text))
			calls = {(name,) for name in re.findall(r"\bfrm\.(\w+)", text) if name not in own}
			calls |= {tuple(name.split(".")) for name in re.findall(r"\bfrappe\.([a-z_]+(?:\.\w+)*)", text)}
			missing = {
				".".join(call)
				for call in calls
				if not (path in editor and ".".join(call) in of_the_desk)
				# boot.sysdefaults.currency and the like: each part is a name in the layer.
				if not all(re.search(rf"\b{part}\b", layer) for part in call)
			}
			with self.subTest(script=path.name):
				self.assertFalse(missing)

	def test_letter_is_written_in_the_portal(self):
		frappe.set_user(self.missionary)
		editors = portal_forms.get_session()["boot"]["mit_letter_editor"]
		form = portal_forms.get_form(LETTER)
		self.assertEqual(form["letter_field"], editors[LETTER]["blocks_field"])
		words = "<p>Hello <strong>friends</strong></p>"
		values = {
			"missionary": self.record,
			"title": "Form Letter",
			form["letter_field"]: [
				{"name": "new-1", "block_type": "Heading", "heading": "Our first week"},
				{"name": "new-2", "block_type": "Text", "content": words},
			],
		}
		# As the editor asks for it before the first save.
		html = preview(LETTER, {**form["doc"], **values, "name": "new", "__islocal": 1})
		self.assertIn("Our first week", html)
		saved = portal_forms.save(LETTER, values)
		self.assertEqual(
			[block["content"] or "" for block in saved["doc"][form["letter_field"]]],
			["", words],
		)
		self.assertIn("Our first week", preview(LETTER, saved["doc"]))

	def test_who_may_only_read_a_letter_sees_it_as_saved(self):
		letter = make(
			{
				"doctype": LETTER,
				"missionary": self.record,
				"title": "Form Letter",
				"blocks": [{"block_type": "Heading", "heading": "Our first week"}],
			}
		)
		changed = {**letter.as_dict(), "blocks": [{"block_type": "Heading", "heading": "Made up"}]}
		with patch.object(type(letter), "has_permission", lambda doc, ptype="read", **kw: ptype == "read"):
			html = preview(LETTER, changed)
		self.assertIn("Our first week", html)
		self.assertNotIn("Made up", html)

	def test_account_without_the_desk(self):
		church = make({"doctype": CHURCH, "church_name": "Form Chapel", "status": "Active"}).name
		user = make_user("church-form", "Church User")
		make({"doctype": "User Permission", "user": user, "allow": CHURCH, "for_value": church})
		frappe.get_doc(CHURCH, church).add_comment("Comment", "For the office only")
		frappe.set_user(user)
		form = portal_forms.get_form(CHURCH, church)
		self.assertIsNone(form["desk_url"])
		self.assertEqual(form["title"], "Form Chapel")
		self.assertIsNone(portal_forms.get_related(CHURCH, church)["comments"])
		self.assertEqual(form["can"]["write"], frappe.has_permission(CHURCH, "write", doc=church))
