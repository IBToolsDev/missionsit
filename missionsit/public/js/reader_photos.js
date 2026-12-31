// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).
//
// Included on every desk page (app_include_js). On records whose photos readers see
// (frappe.boot.mit_reader_photos, from missionsit.reader_photos), warn when a saved photo is private, since
// readers would get a broken picture, and offer to make it public.

(() => {
	const TYPES = ["Attach Image", "Text Editor", "Code"];
	let registered = false;

	const hasPrivatePhoto = (doc, fields) =>
		fields.some((df) => {
			const value = doc[df.fieldname];
			if (df.fieldtype === "Table") {
				const rowFields = frappe.get_meta(df.options)?.fields || [];
				return (value || []).some((row) => hasPrivatePhoto(row, rowFields));
			}
			if (!TYPES.includes(df.fieldtype) || typeof value !== "string") return false;
			return df.fieldtype === "Attach Image"
				? value.includes("/private/files/")
				: /<img\b[^>]*\/private\/files\//i.test(value);
		});

	async function makePublic(frm) {
		if (frm.is_dirty()) {
			await frm.save();
			if (frm.is_dirty()) return;
		}
		const { made, left } = await frappe.xcall("missionsit.reader_photos.make_photos_public", {
			doctype: frm.doctype,
			name: frm.doc.name,
		});
		await frm.reload_doc();
		if (left) {
			frappe.msgprint(
				__("{0} photos could not be made public. You may not open them, or the file is gone. Upload them again.", [left]),
			);
		} else if (made) {
			frappe.show_alert({ message: __("Readers can see the photos now"), indicator: "green" });
		}
	}

	function warn(frm) {
		if (frm.is_new() || !hasPrivatePhoto(frm.doc, frm.meta.fields)) return;
		frm.set_intro(__("This has a private photo, so readers see a broken picture or none."), "orange");
		if (!frm.perm[0]?.write) return;
		frm.add_custom_button(__("Make Photos Public"), () =>
			frappe.confirm(
				__("Anyone with the link can open a public photo, even before this is published. Is every photo here safe to share, also for people in restricted countries?"),
				() => makePublic(frm),
			),
		);
	}

	function register() {
		const doctypes = frappe.boot?.mit_reader_photos;
		if (registered || !doctypes) return;
		registered = true;
		doctypes.forEach((doctype) => frappe.ui.form.on(doctype, { refresh: warn }));
	}

	register();
	$(document).on("app_ready", register);
})();
