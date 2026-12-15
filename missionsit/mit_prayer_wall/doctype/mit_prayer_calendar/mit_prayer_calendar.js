// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

const CALENDAR_METHOD = "missionsit.mit_prayer_wall.doctype.mit_prayer_calendar.mit_prayer_calendar";

frappe.ui.form.on("Mit Prayer Calendar", {
	setup(frm) {
		frm.set_query("prayer_team", () => ({ filters: { missionary: frm.doc.missionary } }));
		frm.set_query("prayer_request", "days", () => ({
			filters: { missionary: frm.doc.missionary, status: "Active" },
		}));
	},

	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write) return;
		frm.add_custom_button(__("Fill from requests"), async () => {
			if (frm.is_dirty()) await frm.save();
			const added = await frappe.xcall(`${CALENDAR_METHOD}.fill_calendar`, { name: frm.doc.name });
			frappe.show_alert({ message: __("{0} days added.", [added]), indicator: added ? "green" : "orange" });
			frm.reload_doc();
		});
		const label = frm.doc.status === "Sent" ? __("Email to team again") : __("Email to team");
		frm.add_custom_button(label, () => {
			frappe.confirm(__("Email this calendar to the prayer team now?"), async () => {
				if (frm.is_dirty()) await frm.save();
				const count = await frappe.xcall(`${CALENDAR_METHOD}.send_calendar`, { name: frm.doc.name });
				frappe.show_alert({ message: __("Sent to {0} people.", [count]), indicator: "green" });
				frm.reload_doc();
			});
		}).addClass(frm.doc.status === "Draft" ? "btn-primary" : "");
	},
});
