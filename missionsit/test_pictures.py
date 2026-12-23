# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the pictures of letters, pages and profiles: readers see them once the record is published or
sent, and every other private file stays private."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api.web import get_campaign, get_missionaries
from missionsit.mit_correspondence.test_correspondence_records import make, make_missionary, make_supporter
from missionsit.mit_trips.doctype.mit_trips_prayer_partner.mit_trips_prayer_partner import thank_partners
from missionsit.patches import publish_shown_pictures

LETTER = "Mit Correspondence Prayer Letter"
CAMPAIGN = "Mit Correspondence Email Campaign"
PROFILE = "Mit Web App Missionary Profile Page"


def make_file(name: str) -> str:
	"""A private file of the session user, and its address."""
	# As in a real picture, one byte is no text in any encoding that Frappe tries.
	content = b"\x89PNG\r\n\x1a\n\x81" + frappe.generate_hash(length=20).encode()
	return make({"doctype": "File", "file_name": name, "content": content, "is_private": 1}).file_url


class TestPictures(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.user, self.missionary = make_missionary("pictures")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def make_letter(self, **values):
		return make({"doctype": LETTER, "title": "Pictures", "missionary": self.missionary, **values})

	def test_a_published_letter_shows_its_private_pictures(self):
		frappe.set_user(self.user)
		cover, photo, pasted, report = (
			make_file(name) for name in ("cover.png", "photo.png", "pasted.png", "report.txt")
		)
		letter = self.make_letter(
			cover_image=cover,
			attachment=report,
			blocks=[
				{"block_type": "Image", "image": photo},
				{
					"block_type": "Text",
					"content": f'<p><img src="{pasted}?fid=x"> <a href="{report}">Report</a></p>',
				},
			],
		)
		self.assertEqual(letter.cover_image, cover, "a draft keeps its private pictures")
		letter.publish_on_web = 1
		letter.save()
		letter.reload()
		content = letter.blocks[1].content
		self.assertTrue(letter.cover_image.startswith("/files/"))
		self.assertTrue(letter.blocks[0].image.startswith("/files/"))
		self.assertIn('<img src="/files/', content)
		self.assertIn(f'href="{report}"', content)
		self.assertEqual(letter.attachment, report)
		public = frappe.get_doc("File", {"file_url": letter.cover_image, "attached_to_name": letter.name})
		private = frappe.get_doc("File", {"file_url": cover})
		self.assertEqual(public.get_content(encodings=[]), private.get_content(encodings=[]))
		self.assertTrue(private.is_private)
		files = frappe.db.count("File", {"attached_to_name": letter.name})
		letter.save()
		self.assertEqual(
			frappe.db.count("File", {"attached_to_name": letter.name}), files, "one copy is enough"
		)

	def test_a_picture_that_the_writer_may_not_open_stays_private(self):
		foreign = make_file("scan.png")
		frappe.set_user(self.user)
		letter = self.make_letter(publish_on_web=1, blocks=[{"block_type": "Image", "image": foreign}])
		letter.reload()
		self.assertEqual(letter.blocks[0].image, foreign)

	def test_sending_a_letter_publishes_its_pictures(self):
		make_supporter(self.missionary, 1, consent_email=1)
		letter = self.make_letter(blocks=[{"block_type": "Image", "image": make_file("sent.png")}])
		campaign = make(
			{
				"doctype": CAMPAIGN,
				"title": "Pictures",
				"missionary": self.missionary,
				"prayer_letter": letter.name,
			}
		)
		with patch("frappe.sendmail") as sendmail:
			campaign.send_now()
		message = sendmail.call_args.kwargs["message"]
		self.assertIn("/files/sent", message)
		self.assertNotIn("/private/files/", message)

	def test_a_letter_sent_twice_keeps_a_picture_private_that_its_writer_may_not_open(self):
		make_supporter(self.missionary, 1, consent_email=1)
		foreign = make_file("scan.png")
		frappe.set_user(self.user)
		letter = self.make_letter(cover_image=foreign)
		for _time in range(2):
			frappe.set_user(self.user)
			campaign = make(
				{
					"doctype": CAMPAIGN,
					"title": "Pictures",
					"missionary": self.missionary,
					"prayer_letter": letter.name,
				}
			)
			frappe.set_user("Administrator")  # as the scheduler
			with patch("frappe.sendmail"):
				campaign.send_now()
			letter.reload()
			self.assertEqual((letter.status, letter.cover_image), ("Sent", foreign))

	def test_a_trip_report_shows_the_pictures_that_its_email_has(self):
		trip = make({"doctype": "Mit Trips", "trip_name": "Pictures", "missionary": self.missionary}).name
		report = make({"doctype": "Mit Trips Report", "trip": trip, "status": "Draft"})
		pasted, cover = make_file("pasted.png"), make_file("cover.png")
		report.update({"summary": f'<p><img src="{pasted}"></p>', "cover_photo": cover, "status": "Final"})
		report.save()
		report.reload()
		self.assertIn(pasted, report.summary, "nobody was emailed")
		partner = {"partner_name": "Lois", "email": "lois@example.com", "send_updates": 1}
		make(
			{
				"doctype": "Mit Trips Participant",
				"trip": trip,
				"full_name": "Eunice",
				"prayer_partners": [partner],
			}
		)
		with patch("frappe.sendmail") as sendmail:
			self.assertEqual(thank_partners(report), 1)
		self.assertIn('<img src="/files/pasted', sendmail.call_args.kwargs["message"])
		report.reload()
		self.assertIn('<img src="/files/pasted', report.summary)
		self.assertEqual(report.cover_photo, cover)

	def test_a_published_profile_shows_its_photo(self):
		photo = make_file("profile.png")
		page = make({"doctype": PROFILE, "page_title": "Pictures", "missionary": self.missionary})
		page.update({"profile_image": photo, "is_published": 1})
		page.save()
		shown = next(row for row in get_missionaries() if row["name"] == page.name)
		self.assertTrue(shown["image"].startswith("/files/"))

	def test_a_campaign_shows_its_pictures_once_it_is_no_draft(self):
		pasted = make_file("campaign.png")
		campaign = make(
			{
				"doctype": "Mit Web App Campaign",
				"campaign_name": "Pictures",
				"missionary": self.missionary,
				"description": f'<p><img src="{pasted}"></p>',
			}
		)
		campaign.reload()
		self.assertIn(pasted, campaign.description, "a draft keeps its private pictures")
		campaign.status = "Active"
		campaign.save()
		self.assertIn('<img src="/files/campaign', get_campaign(campaign.name)["description"])

	def test_patch_opens_only_what_readers_see(self):
		seen, draft = self.make_letter(), self.make_letter(title="Pictures Draft")
		cover = make_file("old.png")
		frappe.db.set_value(LETTER, [seen.name, draft.name], "cover_image", cover)
		frappe.db.set_value(LETTER, seen.name, "status", "Sent")
		before = frappe.db.get_value(LETTER, seen.name, "modified")
		publish_shown_pictures.execute()
		public = frappe.db.get_value(LETTER, seen.name, "cover_image")
		self.assertTrue(public.startswith("/files/"))
		self.assertEqual(frappe.db.get_value(LETTER, draft.name, "cover_image"), cover)
		self.assertEqual(frappe.db.get_value(LETTER, seen.name, "modified"), before)
		publish_shown_pictures.execute()
		self.assertEqual(frappe.db.get_value(LETTER, seen.name, "cover_image"), public)
