// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// What a gift, a pledge and a recurring gift share on the form: the missionary follows the supporter, and a
// new one starts with the fund of its pledge or gift page, or else the default fund. Each of the three forms
// includes this file.

const giftForm = {
	onload(frm) {
		frm.last_supporter = frm.doc.supporter;
		frm.filled_fund = null;
		fillFund(frm);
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
	const { fund, missionary, pledge, recurring_donation, donation_page } = frm.doc;
	if (!frm.is_new() || (fund && fund !== frm.filled_fund)) return;
	const starting = await frappe.xcall(
		"missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund.get_starting_fund",
		{ missionary, pledge, recurring_donation, donation_page },
		"GET",
	);
	if (!frm.is_new() || frm.doc.missionary !== missionary || (frm.doc.fund || null) !== (fund || null)) return;
	frm.filled_fund = starting;
	if ((fund || null) !== starting) await frm.set_value("fund", starting);
}
