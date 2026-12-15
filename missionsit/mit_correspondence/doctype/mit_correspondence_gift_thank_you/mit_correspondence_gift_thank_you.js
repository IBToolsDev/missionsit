// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

const THANKS_METHOD =
	"missionsit.mit_correspondence.doctype.mit_correspondence_gift_thank_you.mit_correspondence_gift_thank_you";

frappe.ui.form.on("Mit Correspondence Gift Thank You", {
	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write || frm.doc.status !== "To Thank") return;
		frm.add_custom_button(__("Email thanks"), () => {
			frappe.confirm(__("Email the message to the supporter now?"), async () => {
				if (frm.is_dirty()) await frm.save();
				await frappe.xcall(`${THANKS_METHOD}.email_thanks`, { name: frm.doc.name });
				frappe.show_alert({ message: __("Thanked by email."), indicator: "green" });
				frm.reload_doc();
			});
		}).addClass("btn-primary");
		frm.add_custom_button(__("Mark thanked"), () => {
			frappe.prompt(
				[
					{
						fieldname: "thank_by",
						fieldtype: "Select",
						label: __("Thanked By"),
						options: ["Card", "Letter", "Phone Call", "Visit", "Text Message", "Email"],
						reqd: 1,
					},
				],
				async ({ thank_by }) => {
					frm.set_value({ status: "Thanked", thank_by });
					await frm.save();
				},
				__("Mark thanked")
			);
		});
	},
});
