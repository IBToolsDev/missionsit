// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Correspondence Email Campaign", {
	setup(frm) {
		frm.set_query("mailing_list", () => ({ filters: { missionary: frm.doc.missionary, is_active: 1 } }));
		frm.set_query("prayer_letter", () => ({ filters: { missionary: frm.doc.missionary } }));
		frm.set_query("newsletter", () => ({ filters: { missionary: frm.doc.missionary } }));
	},
});
