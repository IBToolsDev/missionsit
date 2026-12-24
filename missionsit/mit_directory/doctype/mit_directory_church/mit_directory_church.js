// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Church: the form opens on its Directory tab, on what missionaries share about the church to help the
// missionaries who come after them.
//  - Who has helped keep it current, and how fresh it is, with buttons to add an update or a note, or to
//    confirm the details.
//  - The original listing (Info & Sources), one line for each "Label: value" part.
//  - The updates missionaries have added since, newest first, with who added each and where it came from.
//  - Their notes, and the places to stay that the church offers visiting missionaries.
// A website opens in a new tab, an email in the mail program, and a phone number calls. A new church opens
// on Details, where its name goes.

const URL_PATTERN = /\b(?:https?:\/\/|www\.)[^\s<>"']*[^\s<>"'.,;:!?)]/gi;
const EMAIL_PATTERN = /\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b/g;
const PHONE_LABELS = ["phone", "tel", "telephone", "fax", "mobile", "cell"];
const FRESH_DAYS = 365;

frappe.ui.form.on("Mit Directory Church", {
	refresh(frm) {
		showShared(frm);
		if (frm.is_new()) frm.scroll_to_field("church_name");
	},
});

frappe.ui.form.on("Mit Directory Church Info Change", { info_changes_remove: showShared });
frappe.ui.form.on("Mit Directory Church Note", { public_notes_remove: showShared });

function showShared(frm) {
	const wrapper = frm.get_field("info_sources_view")?.$wrapper;
	if (!wrapper) return;
	if (frm.is_new()) {
		wrapper.empty();
		return;
	}
	wrapper.html(`
		<div class="mit-shared" style="display: grid; gap: 18px">
			${intro(frm)}
			${freshness(frm)}
			${originalListing(frm)}
			${updates(frm)}
			${notes(frm)}
			${placesToStay(frm)}
		</div>`);
	wrapper.find(".mit-shared__add").on("click", () => addUpdate(frm));
	wrapper.find(".mit-shared__note").on("click", () => addNote(frm));
	wrapper.find(".mit-shared__stay").on("click", (event) => {
		event.preventDefault();
		frm.scroll_to_field("accommodations");
	});
	wrapper.find(".mit-shared__confirm").on("click", () =>
		frappe.new_doc("Mit Directory Church Verification", { church: frm.doc.name }),
	);
}

// The name the server sent for *user*; "You" for oneself.
function userName(frm, user) {
	return user === frappe.session.user ? __("You") : frm.doc.__onload?.user_names?.[user] || frappe.user.full_name(user);
}

// What this panel is for, and the missionaries who have helped keep this church current.
function intro(frm) {
	const users = [
		...(frm.doc.info_changes || []).map((row) => row.added_by),
		...(frm.doc.public_notes || []).map((row) => row.added_by),
		frm.doc.verified_by,
	].filter((user) => user && user !== "Administrator");
	const names = [...new Set(users)].map((user) => userName(frm, user));
	let helpers;
	if (!names.length) helpers = __("No one has added to it yet. Be the first to share what you know.");
	else if (names.length === 1) helpers = __("Kept up to date by {0}.", [names[0]]);
	else if (names.length <= 3)
		helpers = __("Kept up to date by {0} and {1}.", [names.slice(0, -1).join(", "), names[names.length - 1]]);
	else helpers = __("Kept up to date by {0} and {1} others.", [names.slice(0, 2).join(", "), names.length - 2]);
	return `
		<div>
			<p style="margin: 0">${__(
				"Every missionary who uses the directory adds what they learn here, so the next one finds the church as it is now.",
			)}</p>
			<p class="small text-muted" style="margin: 4px 0 0">${frappe.utils.escape_html(helpers)}</p>
		</div>`;
}

// When the details were last checked, and the buttons to add to them.
function freshness(frm) {
	const checked = frm.doc.last_verified;
	const days = checked ? frappe.datetime.get_day_diff(frappe.datetime.now_date(), checked) : null;
	const tone = days === null ? "gray" : days <= FRESH_DAYS ? "green" : "orange";
	const who = frm.doc.verified_by ? userName(frm, frm.doc.verified_by) : null;
	const text =
		days === null
			? __("Not checked yet")
			: who
			? __("Checked {0} by {1}", [frappe.datetime.prettyDate(checked), who])
			: __("Checked {0}", [frappe.datetime.prettyDate(checked)]);
	const buttons = [
		frm.perm[0]?.write
			? `<button class="btn btn-xs btn-primary mit-shared__add">${__("Add an update")}</button>
				<button class="btn btn-xs btn-default mit-shared__note">${__("Add a note")}</button>`
			: "",
		frappe.model.can_create("Mit Directory Church Verification")
			? `<button class="btn btn-xs btn-default mit-shared__confirm">${__("Confirm these details")}</button>`
			: "",
	].join(" ");
	return `
		<div style="display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px">
			<span class="indicator-pill ${tone}">${frappe.utils.escape_html(text)}</span>
			<span>${buttons}</span>
		</div>`;
}

// The original church directory list's entry, which never changes.
function originalListing(frm) {
	const rows = toRows(frm.doc.info_sources);
	return `
		<section>
			<h5 style="margin: 0 0 6px">${__("Original listing")}</h5>
			${
				rows
					? `<table style="width: 100%"><tbody>${rows}</tbody></table>`
					: `<p class="text-muted" style="margin: 0">${__("This church was not on the original directory list.")}</p>`
			}
			<p class="small text-muted" style="margin: 6px 0 0">${__(
				"From the original church directory list. It never changes: what has changed since is in the updates.",
			)}</p>
		</section>`;
}

// What missionaries found since, newest first.
function updates(frm) {
	const rows = [...(frm.doc.info_changes || [])].sort(
		(a, b) => (b.added_on || "").localeCompare(a.added_on || "") || b.idx - a.idx,
	);
	const items = rows.map((row, i) => {
		const by = row.added_by ? userName(frm, row.added_by) : __("Someone");
		const when = row.added_on ? frappe.datetime.prettyDate(row.added_on) : "";
		const source = row.source ? ` · ${__("Source")}: ${linkify(row.source, "")}` : "";
		return `
			<li style="padding: 10px 0; border-top: 1px solid var(--border-color)">
				${i === 0 ? `<span class="indicator-pill blue" style="float: right">${__("Newest")}</span>` : ""}
				<table style="width: 100%"><tbody>${toRows(row.updated_info) || ""}</tbody></table>
				<div class="small text-muted">${frappe.utils.escape_html(by)}${when ? ` · ${when}` : ""}${source}</div>
			</li>`;
	});
	return `
		<section>
			<h5 style="margin: 0 0 6px">${__("Updates from missionaries")}</h5>
			${
				items.length
					? `<ul class="list-unstyled" style="margin: 0">${items.join("")}</ul>`
					: `<p class="text-muted" style="margin: 0">${__(
							"No updates yet. If a phone number, website or service time has changed, add what you found.",
					  )}</p>`
			}
		</section>`;
}

// Missionaries' notes about the church, newest first.
function notes(frm) {
	const rows = [...(frm.doc.public_notes || [])].sort(
		(a, b) => (b.note_date || "").localeCompare(a.note_date || "") || b.idx - a.idx,
	);
	if (!rows.length) return "";
	const items = rows.map((row) => {
		const by = row.added_by ? userName(frm, row.added_by) : __("Someone");
		const when = row.note_date ? ` · ${frappe.datetime.prettyDate(row.note_date)}` : "";
		return `
			<li style="padding: 8px 0; border-top: 1px solid var(--border-color)">
				<div style="white-space: pre-line">${linkify(row.note || "", "")}</div>
				<div class="small text-muted">${frappe.utils.escape_html(by)}${when}</div>
			</li>`;
	});
	return `
		<section>
			<h5 style="margin: 0 0 6px">${__("Notes from missionaries")}</h5>
			<ul class="list-unstyled" style="margin: 0">${items.join("")}</ul>
		</section>`;
}

// The places to stay the church offers visiting missionaries, in a line, with a link to the details.
function placesToStay(frm) {
	const offered = (frm.doc.accommodations || []).filter((row) => row.available);
	if (!offered.length) return "";
	const kinds = [...new Set(offered.map((row) => __(row.accommodation_type || "Other")))].join(", ");
	return `
		<section>
			<h5 style="margin: 0 0 6px">${__("Places to stay")}</h5>
			<p style="margin: 0">${frappe.utils.escape_html(kinds)}
				<a href="#" class="mit-shared__stay" style="margin-left: 6px">${__("See the details")}</a></p>
		</section>`;
}

// A short note for the missionaries who visit next, saved on the church.
function addNote(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("Add a note"),
		fields: [
			{
				fieldname: "note",
				fieldtype: "Small Text",
				label: __("Note"),
				reqd: 1,
				description: __("What would help the next missionary: who to ask for, the best day to call, what they asked of you."),
			},
		],
		primary_action_label: __("Save"),
		primary_action(values) {
			frm.add_child("public_notes", values);
			dialog.hide();
			frm.save();
		},
	});
	dialog.show();
}

// A short form for what changed and where it came from, saved on the church as a new update.
function addUpdate(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("Add an update"),
		fields: [
			{
				fieldname: "updated_info",
				fieldtype: "Small Text",
				label: __("What you found"),
				reqd: 1,
				description: __("One detail a line, such as Phone: 555-0100 or Website: https://example.org"),
			},
			{
				fieldname: "source",
				fieldtype: "Data",
				label: __("Where it came from"),
				description: __("A call to the church, its website, a visit, a bulletin."),
			},
		],
		primary_action_label: __("Save"),
		primary_action(values) {
			frm.add_child("info_changes", values);
			dialog.hide();
			frm.save();
		},
	});
	dialog.show();
}

// *text* as table rows, one for each "Label: value" part, split at "|" or a new line.
function toRows(text) {
	const parts = (text || "")
		.split(/\s*\|\s*|\n+/)
		.map((part) => part.trim())
		.filter(Boolean);
	return parts
		.map((part) => {
			const at = part.indexOf(":");
			const hasLabel = at > 0 && at < 30 && !/^https?$/i.test(part.slice(0, at));
			const label = hasLabel ? part.slice(0, at).trim() : "";
			const value = hasLabel ? part.slice(at + 1).trim() : part;
			return `<tr>
				<th style="width: 9rem; font-weight: 500; color: var(--text-muted); vertical-align: top; padding: 3px 12px 3px 0">${frappe.utils.escape_html(label)}</th>
				<td style="padding: 3px 0; word-break: break-word">${linkify(value, label)}</td>
			</tr>`;
		})
		.join("");
}

// *value* as safe HTML, with its websites, emails and phone number made clickable.
function linkify(value, label) {
	if (PHONE_LABELS.includes(label.toLowerCase()) && /\d{3}/.test(value)) {
		const number = value.replace(/[^\d+]/g, "");
		return `<a href="tel:${number}">${frappe.utils.escape_html(value)}</a>`;
	}
	let html = "";
	let last = 0;
	for (const match of value.matchAll(URL_PATTERN)) {
		html += withEmailLinks(value.slice(last, match.index)) + websiteLink(match[0]);
		last = match.index + match[0].length;
	}
	return html + withEmailLinks(value.slice(last));
}

function websiteLink(url) {
	const href = frappe.utils.escape_html(/^www\./i.test(url) ? `https://${url}` : url);
	return `<a href="${href}" target="_blank" rel="noopener noreferrer">${frappe.utils.escape_html(url)}</a>`;
}

function withEmailLinks(text) {
	return frappe.utils.escape_html(text).replace(EMAIL_PATTERN, (email) => `<a href="mailto:${email}">${email}</a>`);
}
