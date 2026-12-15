// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

const MAILING_METHOD =
	"missionsit.mit_correspondence.doctype.mit_correspondence_postal_mailing.mit_correspondence_postal_mailing";

frappe.ui.form.on("Mit Correspondence Postal Mailing", {
	setup(frm) {
		const own = () => ({ filters: { missionary: frm.doc.missionary } });
		frm.set_query("mailing_list", own);
		frm.set_query("prayer_letter", own);
		frm.set_query("supporter", "recipients", own);
	},

	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write || frm.doc.status !== "Draft") return;
		frm.add_custom_button(__("Get recipients"), async () => {
			if (frm.is_dirty()) await frm.save();
			const { added, no_address } = await frappe.xcall(`${MAILING_METHOD}.get_recipients`, {
				name: frm.doc.name,
			});
			let message = __("{0} recipients added.", [added]);
			if (no_address) message += " " + __("{0} left out with no address.", [no_address]);
			frappe.show_alert({ message, indicator: no_address ? "orange" : "green" }, 7);
			frm.reload_doc();
		});
		if (frm.doc.recipients?.length) {
			frm.add_custom_button(__("Mark sent"), () => {
				frappe.confirm(__("Mark this mailing sent and log it for each recipient?"), async () => {
					if (frm.is_dirty()) await frm.save();
					const count = await frappe.xcall(`${MAILING_METHOD}.mark_sent`, { name: frm.doc.name });
					frappe.show_alert({ message: __("Logged for {0} supporters.", [count]), indicator: "green" });
					frm.reload_doc();
				});
			}).addClass("btn-primary");
		}
	},
});
