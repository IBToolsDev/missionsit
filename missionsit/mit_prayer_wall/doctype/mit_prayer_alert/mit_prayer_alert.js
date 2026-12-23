// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

const ALERT_METHOD = "missionsit.mit_prayer_wall.doctype.mit_prayer_alert.mit_prayer_alert";

frappe.ui.form.on("Mit Prayer Alert", {
	setup(frm) {
		frm.set_query("prayer_team", () => ({ filters: { missionary: frm.doc.missionary } }));
		frm.set_query("prayer_request", () => ({ filters: { missionary: frm.doc.missionary } }));
	},

	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write) return;
		if (frm.doc.status === "Draft") {
			frm.add_custom_button(__("Send alert"), () => {
				frappe.confirm(__("Send this alert to the prayer team now?"), async () => {
					if (frm.is_dirty()) await frm.save();
					const count = await frappe.xcall(`${ALERT_METHOD}.send_alert`, { name: frm.doc.name });
					frappe.show_alert({ message: __("Sent to {0} people.", [count]), indicator: "green" });
					frm.reload_doc();
				});
			}).addClass("btn-primary");
		}
		if (frm.doc.status === "Sent") {
			frm.add_custom_button(__("Mark resolved"), () => {
				frappe.prompt(
					{ fieldname: "resolution", fieldtype: "Small Text", label: __("How It Was Resolved") },
					async ({ resolution }) => {
						if (frm.is_dirty()) await frm.save();
						await frappe.xcall(`${ALERT_METHOD}.resolve_alert`, { name: frm.doc.name, resolution });
						frm.reload_doc();
					},
					__("Mark resolved")
				);
			});
		}
	},
});
