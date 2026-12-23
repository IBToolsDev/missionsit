// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// The Blocks section draws the hidden Blocks table as two columns, Active and Inactive. Drag a block between them
// or up and down; the letter editor offers the active ones in this order. New blocks and groups start inactive.
// A group is a box of blocks that the editor adds all at once: drag blocks into it, then drag it into Active.
// A standard block dropped into a group is copied, so it stays offered on its own too.

const BLOCK_TYPES = [
	"Heading", "Text", "Image", "Two Images", "Three Photos", "Photo & Text", "Prayer Requests", "Praises", "Quote",
	"Scripture", "Callout", "By the Numbers", "Schedule", "Goal", "Video", "Button", "Sign-off", "Divider", "Spacer", "HTML",
];
// Which starting fields each block type uses (the same as the letter editor's own panel).
const SHOWN_FOR = {
	heading: ["Heading", "Prayer Requests", "Praises", "Photo & Text", "Callout", "By the Numbers", "Schedule", "Goal", "Sign-off"],
	content: ["Text", "Quote", "Scripture", "Photo & Text", "Callout", "Sign-off"],
	html: ["HTML"],
	image: ["Image", "Two Images", "Three Photos", "Photo & Text", "Video", "Sign-off"],
	image_2: ["Two Images", "Three Photos"],
	image_3: ["Three Photos"],
	align: ["Photo & Text"],
	caption: ["Image", "Two Images", "Three Photos", "Photo & Text", "Quote", "Scripture", "Goal", "Video"],
	items: ["Prayer Requests", "Praises", "By the Numbers", "Schedule"],
	percent: ["Goal"],
	button_label: ["Button", "Goal", "Video"],
	button_url: ["Button", "Goal", "Video"],
};
const shownFor = (field) => `eval:${JSON.stringify(SHOWN_FOR[field])}.includes(doc.block_type)`;
// Readers of a letter see these pictures. A dialog has no form to say so to the upload window.
const PUBLIC = { make_attachments_public: 1 };

// The four sections of the Editor tab start open; a click closes one, and it stays closed until the page is
// opened again.
const EDITOR_SECTIONS = ["section_look", "section_styles", "section_blocks", "section_doctypes"];

frappe.ui.form.on("Mit Configs Settings", {
	refresh(frm) {
		// The field "enabled" is about AI only, but Frappe shows it beside the title as if the settings were off.
		if (!frm.is_dirty()) frm.page.clear_indicator();
		open_editor_sections(frm);
		render_connected_apps(frm);
		render_help(frm);
		frm.set_query("document_type", "doctypes", () => ({
			filters: { istable: 0, issingle: 0 },
		}));
		blocks_board.draw(frm);
	},
	palette_remove(frm) {
		blocks_board.draw(frm);
	},
	use_recommended_list(frm) {
		frappe.call({
			method: "missionsit.ai.flow_switch.use_recommended_knowledge_doctypes",
			freeze: true,
			callback(r) {
				frappe.show_alert({
					message: __("Added {0} doctypes to Blocked from Flow Knowledge.", [r.message]),
					indicator: "green",
				});
				frm.reload_doc();
			},
		});
	},
});

function open_editor_sections(frm) {
	if (frm.editor_sections_opened) return;
	frm.editor_sections_opened = true;
	frm.layout.sections
		.filter((section) => EDITOR_SECTIONS.includes(section.df && section.df.fieldname))
		.forEach((section) => {
			section.expanded_by_user = true; // Frappe keeps a section open that its user opened
			section.collapse(false);
		});
}

// The FAQ and Help Articles tabs list the questions and articles, which stay their own lists.
function render_help(frm) {
	const help = (frm.doc.__onload || {}).help || {};
	const yes_no = (value, yes, no) =>
		`<span class="indicator-pill ${value ? "green" : "gray"}">${value ? yes : no}</span>`;
	const faq_rows = (help.faqs || []).map(
		(row) => `<tr>
			<td><a href="/desk/mit-configs-faq/${encodeURIComponent(row.name)}">${frappe.utils.escape_html(row.question || row.name)}</a></td>
			<td>${row.category ? __(row.category) : ""}</td>
			<td>${yes_no(row.is_published, __("Published"), __("Draft"))}</td>
			<td>${yes_no(row.has_answer, __("Answered"), __("No answer"))}</td>
		</tr>`,
	);
	help_table(frm, "faq_html", {
		hidden: help.faqs === null || help.faqs === undefined,
		headers: [__("Question"), __("Category"), __("Status"), __("Answer")],
		rows: faq_rows,
		empty: __("No questions yet."),
		buttons: [
			help.can_add_faq && [__("New question"), () => frappe.new_doc("Mit Configs Faq")],
			[__("All questions"), () => frappe.set_route("List", "Mit Configs Faq")],
		],
	});
	const article_rows = (help.articles || []).map(
		(row) => `<tr>
			<td><a href="/desk/help-article/${encodeURIComponent(row.name)}">${frappe.utils.escape_html(row.title || row.name)}</a></td>
			<td>${frappe.utils.escape_html(row.category || "")}</td>
			<td>${yes_no(row.published, __("Published"), __("Draft"))}</td>
			<td>${frappe.datetime.str_to_user(row.modified)}</td>
		</tr>`,
	);
	help_table(frm, "help_articles_html", {
		hidden: help.articles === null || help.articles === undefined,
		headers: [__("Title"), __("Category"), __("Status"), __("Changed")],
		rows: article_rows,
		empty: __("No how-to articles yet."),
		buttons: [
			help.can_add_article && [__("New article"), () => frappe.new_doc("Help Article")],
			[__("All articles"), () => frappe.set_route("List", "Help Article")],
		],
	});
}

function help_table(frm, fieldname, { hidden, headers, rows, empty, buttons }) {
	const wrapper = frm.get_field(fieldname).$wrapper.empty();
	if (hidden) return;
	const actions = $(`<div class="mb-3"></div>`).appendTo(wrapper);
	buttons.filter(Boolean).forEach(([label, action], i) =>
		$(`<button class="btn btn-sm ${i ? "btn-default" : "btn-primary"} mr-2"></button>`)
			.text(label)
			.on("click", action)
			.appendTo(actions),
	);
	if (!rows.length) {
		$(`<p class="text-muted"></p>`).text(empty).appendTo(wrapper);
		return;
	}
	wrapper.append(`<table class="table table-bordered table-sm">
		<thead><tr>${headers.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
		<tbody>${rows.join("")}</tbody>
	</table>`);
}

const blocks_board = {
	// Each standard type has its row; the server adds any missing on save too.
	addStandard(frm) {
		const listed = new Set((frm.doc.palette || []).filter((row) => row.is_standard).map((row) => row.block_type));
		BLOCK_TYPES.filter((type) => !listed.has(type)).forEach((type) =>
			frm.add_child("palette", { label: type, block_type: type, is_standard: 1, is_active: 1 }),
		);
	},

	draw(frm) {
		this.addStandard(frm);
		const wrapper = frm.fields_dict.blocks_board.$wrapper.empty();
		const rows = frm.doc.palette || [];
		const column = (title, active) =>
			$(`<div class="mle-board-col">
				<div class="mle-board-title">${title}</div>
				<div class="mle-board-list mle-board-top" data-active="${active ? 1 : 0}"></div>
			</div>`);
		const board = $(`<div class="mle-board"></div>`).appendTo(wrapper);
		const active = column(__("Active"), true).appendTo(board);
		const inactive = column(__("Inactive"), false).appendTo(board);
		const groupKeys = new Set(rows.filter((row) => row.is_group).map((row) => row.group_key));
		rows.filter((row) => !row.in_group || !groupKeys.has(row.in_group)).forEach((row) => {
			const card = row.is_group ? this.groupCard(frm, row, rows) : this.card(frm, row);
			card.appendTo((row.is_active ? active : inactive).find(".mle-board-list"));
		});
		const buttons = $(`<div class="mle-board-new"></div>`).appendTo(wrapper);
		$(`<button class="btn btn-sm btn-default">${__("New block")}</button>`)
			.on("click", () => this.edit(frm))
			.appendTo(buttons);
		$(`<button class="btn btn-sm btn-default">${__("New group")}</button>`)
			.on("click", () => this.nameGroup(frm))
			.appendTo(buttons);
		this.style();
		if (!window.Sortable) return;
		board.find(".mle-board-top").each((_, list) =>
			window.Sortable.create(list, {
				group: "mle-board",
				animation: 150,
				filter: "button",
				preventOnFilter: false,
				onEnd: () => this.reorder(frm, board),
			}),
		);
		// A group takes blocks, never another group.
		board.find(".mle-board-group-list").each((_, list) =>
			window.Sortable.create(list, {
				group: { name: "mle-board", put: (to, from, dragged) => !dragged.classList.contains("mle-board-group") },
				animation: 150,
				filter: "button",
				preventOnFilter: false,
				onEnd: () => this.reorder(frm, board),
			}),
		);
	},

	card(frm, row) {
		const name = row.is_standard ? __(row.block_type) : frappe.utils.escape_html(row.label || "");
		const kind = row.is_standard ? __("Standard") : __(row.block_type);
		const card = $(`<div class="mle-board-card" data-name="${frappe.utils.escape_html(row.name)}">
			<span class="mle-board-grip">⠿</span>
			<span class="mle-board-label">${name}</span>
			<span class="mle-board-kind">${kind}</span>
		</div>`);
		if (!row.is_standard) {
			$(`<button class="btn btn-xs btn-link">${__("Edit")}</button>`)
				.on("click", () => this.edit(frm, row))
				.appendTo(card);
			$(`<button class="btn btn-xs btn-link text-danger">${__("Delete")}</button>`)
				.on("click", () => this.remove(frm, row))
				.appendTo(card);
		}
		return card;
	},

	groupCard(frm, group, rows) {
		const blocks = rows.filter((row) => row.in_group === group.group_key);
		const card = $(`<div class="mle-board-card mle-board-group" data-name="${frappe.utils.escape_html(group.name)}">
			<div class="mle-board-group-head">
				<span class="mle-board-grip">⠿</span>
				<span class="mle-board-label">▤ ${frappe.utils.escape_html(group.label || "")}</span>
				<span class="mle-board-kind">${__("Group of {0}", [blocks.length])}</span>
			</div>
			<div class="mle-board-list mle-board-group-list" data-group="${frappe.utils.escape_html(group.group_key)}"></div>
		</div>`);
		const head = card.find(".mle-board-group-head");
		[
			[__("Rename"), () => this.nameGroup(frm, group), ""],
			[__("Ungroup"), () => this.ungroup(frm, group), ""],
			[__("Delete"), () => this.removeGroup(frm, group), "text-danger"],
		].forEach(([label, action, cls]) =>
			$(`<button class="btn btn-xs btn-link ${cls}">${label}</button>`).on("click", action).appendTo(head),
		);
		const list = card.find(".mle-board-group-list");
		blocks.forEach((row) => this.card(frm, row).appendTo(list));
		if (!blocks.length) list.attr("data-empty", __("Drag blocks here"));
		return card;
	},

	// Read the order back from the board: active first, then inactive, each in board order, a group's blocks
	// right after it. A standard block dropped into a group becomes a copy there and goes back to its place.
	reorder(frm, board) {
		const before = frm.doc.palette || [];
		const byName = Object.fromEntries(before.map((row) => [row.name, row]));
		const ordered = [];
		const seen = new Set();
		board.find(".mle-board-top").each((_, list) => {
			const isActive = cint(list.dataset.active);
			$(list)
				.children(".mle-board-card")
				.each((_, card) => {
					const row = byName[card.dataset.name];
					if (!row) return;
					seen.add(row);
					row.is_active = isActive;
					row.in_group = "";
					ordered.push(row);
					if (!row.is_group) return;
					$(card)
						.find(".mle-board-group-list > .mle-board-card")
						.each((_, inner) => {
							let member = byName[inner.dataset.name];
							if (!member) return;
							if (member.is_standard) {
								member = frm.add_child("palette", { label: member.block_type, block_type: member.block_type });
							} else {
								seen.add(member);
							}
							member.in_group = row.group_key;
							member.is_active = isActive;
							ordered.push(member);
						});
				});
		});
		// Rows the board did not place (a standard block copied into a group) keep their old place.
		before.forEach((row, i) => {
			if (!seen.has(row) && !row.in_group) ordered.splice(Math.min(i, ordered.length), 0, row);
		});
		ordered.sort((a, b) => b.is_active - a.is_active);
		ordered.forEach((row, i) => (row.idx = i + 1));
		frm.doc.palette = ordered;
		this.changed(frm);
	},

	changed(frm) {
		frm.refresh_field("palette");
		frm.dirty();
		this.draw(frm);
	},

	// Name a new group, or rename one.
	nameGroup(frm, group) {
		frappe.prompt(
			{ fieldname: "label", fieldtype: "Data", label: __("Group name"), reqd: 1, default: group?.label || "" },
			({ label }) => {
				label = label.trim();
				if (this.taken(frm, label, group)) return;
				if (group) group.label = label;
				else
					frm.add_child("palette", {
						label,
						is_group: 1,
						group_key: frappe.utils.get_random(10),
						is_active: 0,
					});
				this.changed(frm);
			},
			group ? __("Rename group") : __("New group"),
			group ? __("Save") : __("Add"),
		);
	},

	// Its blocks go back out as single blocks where the group was; the group goes.
	ungroup(frm, group) {
		const rows = frm.doc.palette || [];
		const blocks = rows.filter((row) => row.in_group === group.group_key);
		blocks.forEach((row) => (row.in_group = ""));
		const at = rows.indexOf(group);
		const rest = rows.filter((row) => row !== group && !blocks.includes(row));
		blocks.forEach((row) => (row.is_active = group.is_active));
		rest.splice(Math.max(at, 0), 0, ...blocks);
		rest.forEach((row, i) => (row.idx = i + 1));
		frm.doc.palette = rest;
		this.changed(frm);
	},

	removeGroup(frm, group) {
		frappe.confirm(
			__("Delete the group {0} and its blocks? Letters that used it keep their copy.", [group.label.bold()]),
			() => {
				frm.doc.palette = (frm.doc.palette || []).filter(
					(row) => row !== group && row.in_group !== group.group_key,
				);
				frm.doc.palette.forEach((row, i) => (row.idx = i + 1));
				this.changed(frm);
			},
		);
	},

	// Blocks and groups the editor lists each need their own name; blocks inside a group need none.
	taken(frm, label, self) {
		const clash = (frm.doc.palette || []).some(
			(other) =>
				other !== self &&
				!other.is_standard &&
				!other.in_group &&
				(other.label || "").toLowerCase() === label.toLowerCase(),
		);
		if (clash) frappe.msgprint(__("Two blocks are called {0}. Give each block its own name.", [label]));
		return clash;
	},

	// Create a block (row empty) or change a saved one.
	edit(frm, row) {
		const field = (fieldname, fieldtype, label, extra = {}) => ({
			fieldname,
			fieldtype,
			label,
			depends_on: shownFor(fieldname),
			...extra,
		});
		const dialog = new frappe.ui.Dialog({
			title: row ? __("Edit block") : __("New block"),
			fields: [
				{ fieldname: "label", fieldtype: "Data", label: __("Name"), reqd: 1,
					description: __("Shown in the editor's list of blocks.") },
				{ fieldname: "block_type", fieldtype: "Select", label: __("Block Type"), reqd: 1,
					options: BLOCK_TYPES.join("\n"), default: "Text" },
				{ fieldname: "section_content", fieldtype: "Section Break", label: __("Starts With") },
				field("heading", "Data", __("Heading")),
				field("content", "Text Editor", __("Content")),
				field("html", "Code", __("HTML"), { options: "HTML",
					description: __("Scripts and event handlers are removed before the letter is sent or shown.") }),
				field("image", "Attach Image", __("Image"), { options: PUBLIC }),
				field("image_2", "Attach Image", __("Image 2"), { options: PUBLIC }),
				field("image_3", "Attach Image", __("Image 3"), { options: PUBLIC }),
				field("align", "Select", __("Photo Side"), { options: "Left\nRight", default: "Left" }),
				field("caption", "Data", __("Caption")),
				field("items", "Small Text", __("Items"), {
					description: __("One a line. By the Numbers: number | label. Schedule: date | place."),
				}),
				field("percent", "Percent", __("Percent")),
				field("button_label", "Data", __("Button Label")),
				field("button_url", "Data", __("Button URL"), { options: "URL" }),
			],
			primary_action_label: row ? __("Save") : __("Add"),
			primary_action: (values) => {
				const label = (values.label || "").trim();
				if (!row?.in_group && this.taken(frm, label, row)) return;
				// Keep only the fields this type shows, so a changed type leaves no hidden content behind.
				const data = { label, block_type: values.block_type };
				Object.keys(SHOWN_FOR).forEach((key) => {
					data[key] = SHOWN_FOR[key].includes(values.block_type) ? values[key] || "" : "";
				});
				if (row) Object.assign(row, data);
				else frm.add_child("palette", { ...data, is_active: 0, is_standard: 0 });
				frm.refresh_field("palette");
				frm.dirty();
				dialog.hide();
				this.draw(frm);
			},
		});
		if (row) dialog.set_values(row);
		dialog.show();
	},

	remove(frm, row) {
		frappe.confirm(__("Delete the block {0}? Letters that used it keep their copy.", [row.label.bold()]), () => {
			frm.doc.palette = (frm.doc.palette || []).filter((other) => other !== row);
			frm.doc.palette.forEach((other, i) => (other.idx = i + 1));
			this.changed(frm);
		});
	},

	style() {
		if (document.getElementById("mle-board-css")) return;
		$(`<style id="mle-board-css">
			.mle-board { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
			.mle-board-col { background: var(--subtle-fg); border-radius: var(--border-radius-lg); padding: 10px; }
			.mle-board-title { font-weight: 600; font-size: var(--text-sm); margin-bottom: 8px; }
			.mle-board-list { min-height: 80px; display: flex; flex-direction: column; gap: 6px; }
			.mle-board-card { display: flex; align-items: center; gap: 8px; padding: 6px 10px; cursor: grab;
				background: var(--card-bg); border: 1px solid var(--border-color); border-radius: var(--border-radius); }
			.mle-board-grip { color: var(--text-muted); }
			.mle-board-label { font-size: var(--text-sm); flex: 1; }
			.mle-board-kind { font-size: var(--text-xs); color: var(--text-muted); }
			.mle-board-new { margin-top: 12px; display: flex; gap: 8px; }
			.mle-board-group { flex-direction: column; align-items: stretch; gap: 6px; border-style: dashed; border-width: 2px; }
			.mle-board-group-head { display: flex; align-items: center; gap: 8px; }
			.mle-board-group-list { min-height: 44px; padding: 6px; border-radius: var(--border-radius); background: var(--subtle-fg); }
			.mle-board-group-list[data-empty]:empty::before { content: attr(data-empty); display: block; text-align: center;
				color: var(--text-muted); font-size: var(--text-xs); padding: 8px 0; }
		</style>`).appendTo(document.head);
	},
};

function render_connected_apps(frm) {
	const onload = frm.doc.__onload || {};
	const apps = onload.connected_apps || [];
	const settings_link = `<a href="/desk/system-settings">${__("System Settings")}</a>`;
	const how = frm.doc.enabled
		? __("Turn MCP on or off with Enable MCP in {0}, on the AI Agents tab.", [settings_link])
		: __("Turn on AI above first. Then turn MCP on with Enable MCP in {0}, on the AI Agents tab.", [
				settings_link,
		  ]);
	const status = `<p>
		<span class="indicator-pill ${onload.mcp_open ? "green" : "gray"}">
			${onload.mcp_open ? __("MCP is open") : __("MCP is closed")}
		</span>
	</p>
	<p class="text-muted">${how}</p>`;
	let body = `<p class="text-muted">${__("No AI app is connected.")}</p>`;
	if (apps.length) {
		const rows = apps
			.map((app) => {
				const tokens = `/desk/oauth-bearer-token?user=${encodeURIComponent(app.user)}&client=${encodeURIComponent(app.client)}`;
				return `<tr>
					<td>${frappe.utils.escape_html(app.app_name)}</td>
					<td>${frappe.utils.escape_html(app.user)}</td>
					<td>${frappe.datetime.str_to_user(app.first_used)}</td>
					<td>${frappe.datetime.str_to_user(app.last_used)}</td>
					<td><a href="${tokens}">${__("Revoke")}</a></td>
				</tr>`;
			})
			.join("");
		body = `<table class="table table-bordered table-sm">
			<thead><tr>
				<th>${__("App")}</th><th>${__("User")}</th><th>${__("First Connected")}</th>
				<th>${__("Last Used")}</th><th></th>
			</tr></thead>
			<tbody>${rows}</tbody>
		</table>`;
	}
	frm.get_field("connected_apps_html").$wrapper.html(status + body);
}
