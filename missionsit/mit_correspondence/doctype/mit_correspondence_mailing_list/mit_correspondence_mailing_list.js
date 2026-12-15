// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

const LIST_METHOD =
	"missionsit.mit_correspondence.doctype.mit_correspondence_mailing_list.mit_correspondence_mailing_list";

frappe.ui.form.on("Mit Correspondence Mailing List", {
	setup(frm) {
		frm.set_query("supporter", "members", () => ({ filters: { missionary: frm.doc.missionary } }));
	},

	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write) return;
		frm.add_custom_button(__("Add supporters"), () => {
			const dialog = new frappe.ui.Dialog({
				title: __("Add supporters"),
				fields: [
					{
						fieldname: "help",
						fieldtype: "HTML",
						options: `<p class="text-muted">${__(
							"Adds the missionary's active supporters who like to hear from you this way. Tick none to add all."
						)}</p>`,
					},
					{ fieldname: "Email", fieldtype: "Check", label: __("Email") },
					{ fieldname: "Paper", fieldtype: "Check", label: __("Paper") },
					{ fieldname: "Both", fieldtype: "Check", label: __("Both") },
				],
				primary_action_label: __("Add"),
				async primary_action(values) {
					dialog.hide();
					if (frm.is_dirty()) await frm.save();
					const preferences = ["Email", "Paper", "Both"].filter((key) => values[key]);
					const added = await frappe.xcall(`${LIST_METHOD}.add_supporters`, {
						name: frm.doc.name,
						preferences,
					});
					frappe.show_alert({ message: __("{0} supporters added.", [added]), indicator: "green" });
					frm.reload_doc();
				},
			});
			dialog.show();
		});
	},
});
