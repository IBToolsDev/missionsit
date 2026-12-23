// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// What a gift, a pledge and a recurring gift share on the form: the missionary follows the supporter, only the
// supporter's own pledges are offered, and a new one starts with the fund of its pledge or gift page, or else
// the default fund. Each of the three forms includes this file.

const giftForm = {
	setup(frm) {
		if (!frm.fields_dict.pledge) return;
		frm.set_query("pledge", () => (frm.doc.supporter ? { filters: { supporter: frm.doc.supporter } } : {}));
	},

	onload(frm) {
		frm.filled_fund = null;
		fillFund(frm);
	},

	// Also when the form goes back to a gift that was open before.
	refresh(frm) {
		frm.last_supporter = frm.doc.supporter;
	},

	// A supporter may give to another missionary's project, so only a missionary that came from the supporter
	// before this one is replaced.
	async supporter(frm) {
		const { supporter } = frm.doc;
		if (!supporter) return;
		const before = await supporterMissionary(frm.last_supporter);
		const missionary = await supporterMissionary(supporter);
		if (frm.doc.supporter !== supporter) return;
		frm.last_supporter = supporter;
		if (!frm.doc.missionary || frm.doc.missionary === before) {
			await frm.set_value("missionary", missionary || "");
		}
	},

	missionary: fillFund,
	pledge: fillFund,
	recurring_donation: fillFund,
	donation_page: fillFund,
};

async function supporterMissionary(name) {
	if (!name) return null;
	const { message } = await frappe.db.get_value("Mit Contacts Supporter", name, "missionary");
	return message?.missionary;
}

// The server fills an empty fund in the same way when the record is saved.
async function fillFund(frm) {
	const { missionary, pledge, recurring_donation, donation_page } = frm.doc;
	const links = { missionary, pledge, recurring_donation, donation_page };
	const mayFill = () => frm.is_new() && (!frm.doc.fund || frm.doc.fund === frm.filled_fund);
	if (!mayFill()) return;
	const starting = await frappe.xcall(
		"missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund.get_starting_fund",
		links,
		"GET",
	);
	// Another link may have changed in the meantime, and has asked again.
	if (Object.keys(links).some((field) => frm.doc[field] !== links[field]) || !mayFill()) return;
	frm.filled_fund = starting;
	if ((frm.doc.fund || null) !== starting) await frm.set_value("fund", starting);
}
