// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

{% include "missionsit/public/js/gift_form.js" %}

frappe.ui.form.on("Mit Stewardship Recurring Donation", giftForm);

frappe.ui.form.on("Mit Stewardship Recurring Donation", {
	supporter: fillPledge,
	currency: fillPledge,
});

// Most recurring gifts pay the supporter's pledge, so the only one of a supporter in the gift's currency is
// filled in.
async function fillPledge(frm) {
	const { supporter, currency } = frm.doc;
	const pledges = supporter
		? await frappe.db.get_list("Mit Stewardship Pledge", {
				filters: { supporter, status: ["in", ["Promised", "Giving"]], frequency: ["!=", "One-time"] },
				fields: ["name", "currency"],
		  })
		: [];
	const own = (value) => value || frappe.boot.sysdefaults.currency;
	const names = pledges.filter((pledge) => own(pledge.currency) === own(currency)).map((pledge) => pledge.name);
	if (frm.doc.supporter !== supporter || frm.doc.currency !== currency || names.includes(frm.doc.pledge)) return;
	await frm.set_value("pledge", names.length === 1 ? names[0] : "");
}
