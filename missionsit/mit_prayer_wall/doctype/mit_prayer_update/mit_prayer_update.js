// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Prayer Update: Email to team sends it to its prayer team, and marks it Sent.

const UPDATE_METHOD = "missionsit.mit_prayer_wall.doctype.mit_prayer_update.mit_prayer_update";

frappe.ui.form.on("Mit Prayer Update", {
	setup(frm) {
		const own = () => ({ filters: { missionary: frm.doc.missionary } });
		frm.set_query("prayer_team", own);
		frm.set_query("prayer_request", own);
	},

	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write) return;
		const label = frm.doc.status === "Sent" ? __("Email to team again") : __("Email to team");
		frm.add_custom_button(label, () => {
			frappe.confirm(__("Email this update to the prayer team now?"), async () => {
				if (frm.is_dirty()) await frm.save();
				const count = await frappe.xcall(`${UPDATE_METHOD}.send_update`, { name: frm.doc.name });
				frappe.show_alert({ message: __("Sent to {0} people.", [count]), indicator: "green" });
				frm.reload_doc();
			});
		}).addClass(frm.doc.status === "Draft" ? "btn-primary" : "");
	},
});
