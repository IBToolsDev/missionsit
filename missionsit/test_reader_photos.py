# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for photos that readers see: which fields upload as public, what happens to pictures pasted into a
letter, and who may make a private photo public."""

import base64
import io

import frappe
from frappe.tests import IntegrationTestCase
from PIL import Image

from missionsit import reader_photos

LETTER = "Mit Correspondence Prayer Letter"
SETTING = "only_allow_system_managers_to_upload_public_files"


def make_png() -> bytes:
	"""A small picture unlike any other, since Frappe keeps one file for the same picture."""
	color = tuple(bytes.fromhex(frappe.generate_hash(length=6)))
	stream = io.BytesIO()
	Image.frombytes("RGB", (4, 4), bytes(color) * 15 + frappe.generate_hash(length=3).encode()).save(
		stream, "PNG"
	)
	return stream.getvalue()


def add_file(content: bytes | str, name: str = "field.png", **values):
	return frappe.get_doc(
		{"doctype": "File", "file_name": name, "content": content, "is_private": 1, **values}
	).insert(ignore_permissions=True)


def make_letter(**values):
	user = frappe.session.user
	frappe.set_user("Administrator")
	name = f"Photo Writer {frappe.generate_hash(length=6)}"
	missionary = frappe.get_doc({"doctype": "Mit Directory Missionaries", "missionary_name": name})
	missionary.user = None if user == "Administrator" else user
	missionary.insert(ignore_mandatory=True)
	frappe.set_user(user)
	doc = frappe.new_doc(LETTER)
	doc.update({"title": f"Letter of {name}", "missionary": missionary.name, "letter_date": "2026-12-15"})
	return doc.update(values)


def make_user(*roles: str) -> str:
	email = f"photos-{frappe.generate_hash(length=6)}@example.com"
	user = frappe.get_doc(
		{"doctype": "User", "email": email, "first_name": "Photo", "send_welcome_email": 0}
	).insert(ignore_permissions=True)
	user.add_roles(*roles)
	return email


class TestReaderPhotos(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_photos_for_readers_upload_as_public_and_others_do_not(self):
		for doctype, field, public in (
			(LETTER, "cover_image", 1),
			("Mit Correspondence Newsletter", "cover_image", 1),
			("Mit Trips Update", "cover_image", 1),
			(reader_photos.PROFILE, "profile_image", 1),
			("Mit Configs Settings", "logo", 1),
			("Mit Configs Editor Style", "logo", 1),
			("Mit Configs Editor Palette Block", "image", 1),
			("Mit Contacts Supporter", "photo", 0),
			("Mit Configs Help Request", "screenshot", 0),
			("Mit Stewardship Expense", "receipt", 0),
			("Mit Missionary Document", "scan", 0),
			("Mit Web App Story", "cover_image", 0),
		):
			df = frappe.get_meta(doctype).get_field(field)
			self.assertEqual(frappe.utils.cint(df.make_attachment_public), public, (doctype, field))
			self.assertFalse(public and not df.description, (doctype, field))

	def test_only_records_for_readers_are_watched(self):
		watched = reader_photos.get_reader_doctypes()
		for doctype in (LETTER, "Mit Correspondence Email Campaign", "Mit Trips Update"):
			self.assertIn(doctype, watched)
		for doctype in ("Mit Correspondence Prayer Card", "Mit Tentmaker Report", "Mit Contacts Supporter"):
			self.assertNotIn(doctype, watched)
		self.assertRaises(
			frappe.ValidationError, reader_photos.make_photos_public, "Mit Correspondence Prayer Card", "x"
		)

	def paste(self):
		picture = f'<p>Hi</p><img src="data:image/png;base64,{base64.b64encode(make_png()).decode()}">'
		doc = make_letter()
		doc.append("blocks", {"block_type": "Text", "content": picture})
		return doc.insert(ignore_permissions=True).blocks[0].content

	def test_a_picture_pasted_into_a_letter_is_public(self):
		content = self.paste()
		self.assertIn('src="/files/', content)
		self.assertNotIn("data:", content)

	def test_a_pasted_picture_stays_private_for_a_user_who_may_not_upload_public_files(self):
		frappe.db.set_single_value("System Settings", SETTING, 1)
		frappe.clear_document_cache("System Settings", "System Settings")
		self.addCleanup(frappe.clear_document_cache, "System Settings", "System Settings")
		frappe.set_user(make_user("Missionary"))
		self.assertIn('src="/private/files/', self.paste())

	def test_private_photos_are_replaced_by_public_copies(self):
		cover, inside = add_file(make_png()), add_file(make_png())
		doc = make_letter(cover_image=cover.file_url)
		text = f'<p>/private/files/ is a word</p><img alt="x" src="{inside.unique_url}">'
		doc.append("blocks", {"block_type": "Text", "content": text})
		doc.append("blocks", {"block_type": "Image", "image": cover.file_url})
		doc.insert(ignore_permissions=True)

		self.assertEqual(reader_photos.make_photos_public(LETTER, doc.name), {"made": 2, "left": 0})
		doc.reload()
		self.assertTrue(doc.cover_image.startswith("/files/"))
		self.assertEqual(doc.blocks[1].image, doc.cover_image)
		self.assertIn('src="/files/', doc.blocks[0].content)
		self.assertIn("/private/files/ is a word", doc.blocks[0].content)
		copy = frappe.get_doc("File", {"file_url": doc.cover_image, "attached_to_name": doc.name})
		self.assertEqual(copy.get_content(), cover.get_content())
		cover.reload()
		self.assertTrue(cover.is_private and cover.exists_on_disk())
		self.assertEqual(reader_photos.make_photos_public(LETTER, doc.name), {"made": 0, "left": 0})

	def test_a_file_that_is_no_photo_is_left(self):
		note = add_file("Passport numbers", "note.txt")
		doc = make_letter(cover_image=note.file_url).insert(ignore_permissions=True)
		self.assertEqual(reader_photos.make_photos_public(LETTER, doc.name), {"made": 0, "left": 1})
		self.assertEqual(frappe.db.get_value(LETTER, doc.name, "cover_image"), note.file_url)

	def test_nobody_publishes_a_photo_they_may_not_open(self):
		photo = add_file(make_png())
		frappe.set_user(make_user("Missionary"))
		doc = make_letter(cover_image=photo.file_url).insert()
		self.assertEqual(reader_photos.make_photos_public(LETTER, doc.name), {"made": 0, "left": 1})

	def make_report(self, photo, **values):
		"""A paper record with *photo* in a block, saved by the user of the session."""
		doc = frappe.new_doc("Mit Correspondence Prayer Card")
		doc.update({"card_name": frappe.generate_hash(length=8), "tagline": "Pray for us", **values})
		doc.append("blocks", {"block_type": "Image", "image": photo.file_url})
		return doc.insert(ignore_permissions=True, ignore_mandatory=True)

	def can_open(self, url: str, user: str) -> bool:
		before = frappe.session.user
		frappe.set_user(user)
		try:
			return bool(reader_photos.find_file_by_url(url))
		finally:
			frappe.set_user(before)

	def test_whoever_may_read_a_paper_record_sees_its_private_photos(self):
		reader, stranger = make_user("System Manager"), make_user("Church User")
		frappe.set_user(make_user("Missionary"))
		photo = add_file(make_png())
		self.assertFalse(self.can_open(photo.file_url, reader))
		first = self.make_report(photo)
		photo.reload()
		self.assertEqual((photo.attached_to_name, photo.is_private), (first.name, 1))
		self.assertTrue(self.can_open(photo.file_url, reader))
		self.assertFalse(self.can_open(photo.file_url, stranger))

		second = self.make_report(photo)
		for _again in range(2):
			second.save(ignore_permissions=True)
		files = frappe.get_all("File", {"file_url": photo.file_url}, pluck="attached_to_name")
		self.assertEqual(sorted(files), sorted([first.name, second.name]))

	def test_a_photo_the_user_may_not_open_is_not_attached(self):
		photo = add_file(make_png())
		frappe.set_user(make_user("Missionary"))
		self.make_report(photo)
		self.assertFalse(self.can_open(photo.file_url, frappe.session.user))
		self.assertEqual(frappe.db.count("File", {"file_url": photo.file_url}), 1)

	def test_only_a_user_who_may_change_the_letter(self):
		doc = make_letter(cover_image=add_file(make_png()).file_url).insert(ignore_permissions=True)
		frappe.set_user(make_user("Church User"))
		self.assertRaises(frappe.PermissionError, reader_photos.make_photos_public, LETTER, doc.name)
