// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).
//
// Module home: one Vue 3 "island" shared by every module's desk home page (Contacts, Trips,
// Stewardship, Web App and the rest). Each page's server method returns the same payload shape
// (see missionsit/module_home.py) and this file draws it. Vue is a copy in public/vendor, so no
// build step is needed, the same as the Overview and Web App islands.
//
// The Overview is the airmail envelope; each module home is a stamp on it. The header
// carries the module's stamp in its own ink, the work waiting on the reader comes first,
// then the module's own sections, then every list in the module with its count.

import {
	createApp,
	h,
	reactive,
	computed,
	ref,
	onMounted,
	onBeforeUnmount,
	nextTick,
	watch,
} from "/assets/missionsit/vendor/vue-3.5.46/vue.js";

// --- The page around the Home ---------------------------------------------------------------

// What the page around a Home does for it: open a list, a record or a form, call the server, show a
// message. These are the desk's. The Member Portal draws the same Homes and gives mount() its own
// (frontend/src/homeShell.js).
const DESK = {
	icon: (name, size) => frappe.utils.icon(name, size),
	xcall: (...args) => frappe.xcall(...args),
	alert: (message, indicator) => frappe.show_alert?.({ message, indicator }),
	money: (value, currency) => window.format_currency?.(value, currency, 0),
	getChart: () => window.frappe?.Chart,
	copy: (text) => frappe.utils.copy_to_clipboard?.(text),
	openList(doctype, filters) {
		if (filters && Object.keys(filters).length) {
			frappe.route_options = Object.fromEntries(
				Object.entries(filters).map(([field, value]) => [field, listFilter(value)]),
			);
		}
		frappe.set_route("List", doctype);
	},
	openDoc: (doctype, name) => frappe.set_route("Form", doctype, name),
	openSingle: (doctype) => frappe.set_route("Form", doctype),
	newDoc: (doctype) => frappe.new_doc(doctype),
};
let shell = DESK;

// --- Helpers ------------------------------------------------------------------------------

function icon(name, size = "sm") {
	return shell.icon(name || "square", size);
}

function number(value) {
	if (value === null || value === undefined || value === "") return "0";
	const n = Number(value);
	if (Number.isNaN(n)) return String(value);
	return n.toLocaleString(undefined, { maximumFractionDigits: Number.isInteger(n) ? 0 : 1 });
}

function money(value, currency) {
	return (currency && shell.money(value || 0, currency)) || number(Math.round(value || 0));
}

function figure(value, opts = {}) {
	return opts.money ? money(value, opts.currency) : number(value);
}

// The list's filter bar knows a date range only as "Between"; spelled "between", the pair lands in a
// single date box and is refused.
function listFilter(value) {
	return Array.isArray(value) && value[0] === "between" ? ["Between", value[1]] : value;
}

function openList(doctype, filters) {
	if (doctype) shell.openList(doctype, filters);
}

function openDoc(doctype, name) {
	if (doctype && name) shell.openDoc(doctype, name);
}

function openLink(link) {
	if (link.single) shell.openSingle(link.doctype);
	else openList(link.doctype);
}

function dayLabel(iso) {
	if (!iso) return "";
	const d = new Date(`${String(iso).slice(0, 10)}T00:00:00`);
	const today = new Date();
	today.setHours(0, 0, 0, 0);
	const days = Math.round((d - today) / 86400000);
	if (days === 0) return __("Today");
	if (days === 1) return __("Tomorrow");
	if (days === -1) return __("Yesterday");
	const sameYear = d.getFullYear() === today.getFullYear();
	return d.toLocaleDateString(undefined, {
		weekday: Math.abs(days) < 7 ? "short" : undefined,
		day: "numeric",
		month: "short",
		year: sameYear ? undefined : "numeric",
	});
}

function lowerAfterFirst(labels) {
	return labels.map((label, i) => (i ? label.charAt(0).toLowerCase() + label.slice(1) : label)).join(", ");
}

function heading(id, text, extra = null) {
	return h("div", { class: "mh-block__bar" }, [h("h2", { class: "mh-heading", id }, text), extra]);
}

function seeAll(link) {
	if (!link?.doctype) return null;
	return h(
		"button",
		{ type: "button", class: "mh-link", onClick: () => openList(link.doctype, link.filters) },
		[link.label, h("span", { class: "mh-link__arrow", innerHTML: icon("arrow-right", "xs") })],
	);
}

function quiet(text) {
	return h("p", { class: "mh-quiet" }, text);
}

// --- Row actions --------------------------------------------------------------------------

// A row action calls a whitelisted method once. Done rows are remembered by key for as long
// as the page is open, so a reload of the same data keeps them marked.
const done = reactive({});
const busy = reactive({});

function actionKey(row) {
	return `${row.doctype}:${row.name}:${row.action?.label}`;
}

async function runAction(row) {
	const key = actionKey(row);
	busy[key] = true;
	try {
		await shell.xcall(row.action.method, row.action.args || {});
		done[key] = true;
		shell.alert(__(row.action.done), "green");
	} catch (err) {
		shell.alert(err.message || String(err), "red");
	} finally {
		busy[key] = false;
	}
}

function actionButton(row) {
	if (!row.action) return null;
	const key = actionKey(row);
	if (done[key] || row.action.already)
		return h("span", { class: "mh-row__done" }, [h("span", { innerHTML: icon("check") }), __(row.action.done)]);
	return h(
		"button",
		{ type: "button", class: "mh-pill", disabled: !!busy[key], onClick: () => runAction(row) },
		[h("span", { innerHTML: icon(row.action.icon || "check") }), __(row.action.label)],
	);
}

function copy(text) {
	const done = () => shell.alert(__("Link copied"), "green");
	if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(done);
	else shell.copy(text);
}

// --- Header -------------------------------------------------------------------------------

const Header = {
	props: { data: Object },
	setup(props) {
		return () => {
			const d = props.data;
			return h("header", { class: "mh-head" }, [
				h("div", { class: "mh-head__top" }, [
					h("div", { class: "mh-head__title" }, [
						h("span", { class: "mh-stamp", "aria-hidden": "true" }, [
							h("span", { class: "mh-stamp__face", innerHTML: icon(d.icon, "md") }),
						]),
						h("p", { class: "mh-eyebrow" }, d.title),
					]),
					d.actions.length
						? h(
								"div",
								{ class: "mh-head__actions" },
								d.actions.map((a) =>
									a.url
										? h(
												"a",
												{
													key: a.label,
													class: ["mh-button", a.primary && "mh-button--primary"],
													href: a.url,
													target: "_blank",
													rel: "noopener",
												},
												[h("span", { innerHTML: icon(a.icon) }), a.label],
										  )
										: a.copy
										? h("button", { key: a.label, type: "button", class: "mh-button", onClick: () => copy(a.copy) }, [
												h("span", { innerHTML: icon(a.icon) }),
												a.label,
										  ])
										: h(
												"button",
												{
													key: a.label,
													type: "button",
													class: ["mh-button", a.primary && "mh-button--primary"],
													onClick: () => shell.newDoc(a.doctype),
												},
												[h("span", { innerHTML: icon(a.icon) }), a.label],
										  ),
								),
						  )
						: null,
				]),
				d.headline ? h("h1", { class: "mh-headline" }, d.headline) : null,
				d.lede ? h("p", { class: "mh-lede", innerHTML: d.lede }) : null,
				d.stats.length
					? h(
							"ul",
							{ class: "mh-stats", style: { "--mh-stat-count": d.stats.length } },
							d.stats.map((s) =>
								h(
									"li",
									{ key: s.label },
									h(
										"button",
										{
											type: "button",
											class: "mh-stat",
											disabled: !s.doctype,
											onClick: () => openList(s.doctype, s.filters),
										},
										[
											h("span", { class: "mh-stat__value" }, figure(s.value, s)),
											h("span", { class: "mh-stat__label" }, s.label),
											s.hint ? h("span", { class: "mh-stat__hint" }, s.hint) : null,
										],
									),
								),
							),
					  )
					: null,
			]);
		};
	},
};

// --- Needs attention ----------------------------------------------------------------------

const Attention = {
	props: { items: Array },
	setup(props) {
		return () => {
			const waiting = props.items.filter((i) => i.count);
			const clear = props.items.filter((i) => !i.count).map((i) => i.label);
			return h("section", { class: "mh-block", "aria-labelledby": "mh-attention" }, [
				heading("mh-attention", __("Needs attention")),
				waiting.length
					? h(
							"ul",
							{ class: "mh-wait-list" },
							waiting.map((item) =>
								h(
									"li",
									{ key: item.label },
									h(
										"button",
										{ type: "button", class: "mh-wait", onClick: () => openList(item.doctype, item.filters) },
										[
											h("span", { class: "mh-wait__count" }, number(item.count)),
											h("span", { class: "mh-wait__label" }, item.label),
											h("span", { class: "mh-wait__icon", innerHTML: icon(item.icon) }),
										],
									),
								),
							),
					  )
					: null,
				clear.length
					? h("p", { class: "mh-clear" }, [
							h("span", { class: "mh-clear__mark", innerHTML: icon("check") }),
							h(
								"span",
								{},
								waiting.length
									? __("All clear: {0}.", [lowerAfterFirst(clear)])
									: __("Nothing needs attention. All clear: {0}.", [lowerAfterFirst(clear)]),
							),
					  ])
					: null,
			]);
		};
	},
};

// --- Sections -----------------------------------------------------------------------------

// A list of records: title and meta on the left, then a badge, an amount or a date, then an
// action when the row has one.
function ListSection(s) {
	return [
		s.rows.length
			? h(
					"ul",
					{ class: "mh-rows" },
					s.rows.map((r) =>
						h("li", { key: `${r.doctype}:${r.name}`, class: ["mh-row", r.tone && `mh-row--${r.tone}`] }, [
							h(
								"button",
								{ type: "button", class: "mh-row__open", title: r.hint || null, onClick: () => openDoc(r.doctype, r.name) },
								[
									h("span", { class: "mh-row__title" }, r.title),
									r.meta ? h("span", { class: "mh-row__meta" }, r.meta) : null,
								],
							),
							h("span", { class: "mh-row__end" }, [
								r.badge ? h("span", { class: ["mh-badge", r.tone && `mh-badge--${r.tone}`] }, __(r.badge)) : null,
								r.amount !== undefined && r.amount !== null
									? h("span", { class: "mh-row__amount" }, money(r.amount, r.currency))
									: null,
								r.date ? h("time", { class: "mh-row__date", datetime: r.date }, dayLabel(r.date)) : null,
								actionButton(r),
							]),
						]),
					),
			  )
			: quiet(s.empty),
	];
}

// Progress toward a target: raised against a goal, visits against a target, days of a
// furlough gone. Over the target shows full, and says so in the figures.
function ProgressSection(s) {
	return [
		s.rows.length
			? h(
					"ul",
					{ class: "mh-progress" },
					s.rows.map((r) => {
						const pct = r.target ? Math.round(((r.value || 0) / r.target) * 100) : 0;
						const opts = { money: r.money ?? s.money, currency: r.currency ?? s.currency };
						const figures =
							r.unit === "days"
								? __("Day {0} of {1}", [number(r.value), number(r.target)])
								: r.target
								? __("{0} of {1}", [figure(r.value, opts), figure(r.target, opts)])
								: figure(r.value, opts);
						return h("li", { key: `${r.doctype}:${r.name}`, class: "mh-progress__item" }, [
							h("div", { class: "mh-progress__line" }, [
								h("button", { type: "button", class: "mh-progress__name", onClick: () => openDoc(r.doctype, r.name) }, r.title),
								h("span", { class: "mh-progress__figures" }, [
									figures,
									r.target ? h("span", { class: "mh-progress__pct" }, `${pct}%`) : null,
								]),
							]),
							r.meta ? h("p", { class: "mh-progress__meta" }, r.meta) : null,
							r.target
								? h(
										"div",
										{
											// Past the target is good for money raised and bad for money spent.
											class: ["mh-track", pct >= 100 && (s.over === "bad" ? "is-over" : "is-full")],
											role: "progressbar",
											"aria-valuemin": 0,
											"aria-valuemax": 100,
											"aria-valuenow": Math.min(pct, 100),
											"aria-label": r.title,
										},
										h("span", { class: "mh-track__fill", style: { width: `${Math.min(pct, 100)}%` } }),
								  )
								: null,
							r.note ? h("p", { class: "mh-progress__note" }, r.note) : null,
						]);
					}),
			  )
			: quiet(s.empty),
	];
}

// A breakdown as horizontal bars, each opening the list it counts.
function BarsSection(s) {
	const max = Math.max(...s.rows.map((r) => r.value || 0), 0);
	// When any bar has its own colour, every label keeps a dot's width so the labels line up.
	const dotted = s.rows.some((r) => r.color);
	const total = s.rows.reduce((sum, r) => sum + (r.value || 0), 0);
	return [
		s.rows.length && max
			? h("div", {}, [
					s.total_label
						? h("p", { class: "mh-bars__total" }, [
								h("span", { class: "mh-bars__sum" }, figure(total, s)),
								h("span", {}, s.total_label),
						  ])
						: null,
					h(
						"ul",
						{ class: "mh-bars" },
						s.rows.map((r) =>
							h(
								"li",
								{ key: r.label },
								h(
									"button",
									{ type: "button", class: "mh-bar", onClick: () => openList(r.doctype, r.filters) },
									[
										h("span", { class: "mh-bar__label" }, [
											dotted
												? h("span", { class: ["mh-bar__dot", !r.color && "mh-bar__dot--none"], style: { background: r.color || null } })
												: null,
											r.label,
										]),
										h("span", { class: "mh-bar__track" }, [
											h("span", {
												class: "mh-bar__fill",
												style: {
													width: `${Math.max(((r.value || 0) / max) * 100, r.value ? 2 : 0)}%`,
													background: r.color || null,
												},
											}),
										]),
										h("span", { class: "mh-bar__value" }, figure(r.value, s)),
									],
								),
							),
						),
					),
			  ])
			: quiet(s.empty),
	];
}

// A twelve-month trend drawn with frappe.Chart in the module's own ink.
const ChartSection = {
	props: { s: Object },
	setup(props) {
		const host = ref(null);
		const empty = computed(() => !props.s.values?.some((v) => v));
		function draw() {
			const Chart = shell.getChart();
			if (!host.value || empty.value || !Chart) return;
			host.value.innerHTML = "";
			const color = getComputedStyle(host.value).getPropertyValue("--mh-accent").trim() || "#2d4e9c";
			const s = props.s;
			new Chart(host.value, {
				data: { labels: s.labels, datasets: [{ name: "", values: s.values }] },
				type: s.type === "line" ? "line" : "bar",
				height: 220,
				colors: [color],
				axisOptions: { xAxisMode: "tick", xIsSeries: s.type === "line", shortenYAxisNumbers: s.money ? 1 : 0 },
				barOptions: { spaceRatio: 0.5 },
				lineOptions: { regionFill: 1, dotSize: 4 },
				tooltipOptions: { formatTooltipY: (v) => figure(v, s) },
			});
		}
		onMounted(() => nextTick(draw));
		watch(() => props.s, () => nextTick(draw));
		onBeforeUnmount(() => host.value && (host.value.innerHTML = ""));
		return () => {
			const s = props.s;
			const total = (s.values || []).reduce((a, b) => a + (b || 0), 0);
			return h("div", { class: "mh-chart" }, [
				empty.value
					? quiet(s.empty)
					: h("p", { class: "mh-bars__total" }, [
							h("span", { class: "mh-bars__sum" }, figure(s.total ?? total, s)),
							h("span", {}, s.total_label || ""),
					  ]),
				h("div", { class: "mh-chart__host", ref: host, hidden: empty.value }),
			]);
		};
	},
};

// Dated items grouped by day, soonest first.
function DaysSection(s) {
	const days = [];
	for (const r of s.rows) {
		const last = days[days.length - 1];
		if (last && last.date === r.date) last.rows.push(r);
		else days.push({ date: r.date, rows: [r] });
	}
	return [
		days.length
			? h(
					"ol",
					{ class: "mh-days" },
					days.map((d) =>
						h("li", { key: d.date, class: "mh-day" }, [
							h("time", { class: "mh-day__date", datetime: d.date }, dayLabel(d.date)),
							h(
								"ul",
								{ class: "mh-day__items" },
								d.rows.map((r) =>
									h("li", { key: `${r.doctype}:${r.name}:${r.kind || ""}`, class: "mh-day__item" }, [
										h("span", { class: "mh-day__icon", innerHTML: icon(r.icon) }),
										h("button", { type: "button", class: "mh-day__open", onClick: () => openDoc(r.doctype, r.name) }, [
											h("span", { class: "mh-day__title" }, r.title),
											r.meta || r.kind ? h("span", { class: "mh-day__kind" }, r.meta || __(r.kind)) : null,
										]),
										actionButton(r),
									]),
								),
							),
						]),
					),
			  )
			: quiet(s.empty),
	];
}

// Setup steps: what is done, and where to go for what is not.
function ChecklistSection(s) {
	const finished = s.rows.filter((r) => r.done).length;
	return [
		h("p", { class: "mh-check__summary" }, [
			h("span", { class: "mh-bars__sum" }, `${finished}/${s.rows.length}`),
			finished === s.rows.length ? __("Everything is set up.") : __("steps done"),
		]),
		h(
			"ol",
			{ class: "mh-check" },
			s.rows.map((r, i) =>
				h("li", { key: r.label, class: ["mh-check__item", r.done && "is-done"] }, [
					r.done
						? h("span", { class: "mh-check__mark", "aria-hidden": "true", innerHTML: icon("check") })
						: h("span", { class: "mh-check__mark", "aria-hidden": "true" }, String(i + 1)),
					h("div", { class: "mh-check__text" }, [
						h("p", { class: "mh-check__label" }, [r.label, h("span", { class: "sr-only" }, ` ${r.done ? __("(done)") : __("(to do)")}`)]),
						r.hint ? h("p", { class: "mh-check__hint", innerHTML: r.hint }) : null,
					]),
					r.doctype
						? h(
								"button",
								{
									type: "button",
									class: "mh-pill",
									onClick: () => (r.single ? shell.openSingle(r.doctype) : r.done ? openList(r.doctype, r.filters) : shell.newDoc(r.doctype)),
								},
								r.done ? __("Open") : r.single ? __("Set up") : __("Add"),
						  )
						: null,
				]),
			),
		),
	];
}

// Questions and answers, searchable, with a chip per category.
const FaqSection = {
	props: { s: Object },
	setup(props) {
		const query = ref("");
		const category = ref("");
		const categories = computed(() => [...new Set(props.s.rows.map((r) => r.category).filter(Boolean))]);
		const shown = computed(() => {
			const q = query.value.trim().toLowerCase();
			return props.s.rows.filter(
				(r) =>
					(!category.value || r.category === category.value) &&
					(!q || r.question.toLowerCase().includes(q) || (r.text || "").toLowerCase().includes(q)),
			);
		});
		return () => {
			const s = props.s;
			if (!s.rows.length) return quiet(s.empty);
			return h("div", { class: "mh-faq" }, [
				h("div", { class: "mh-faq__tools" }, [
					h("label", { class: "mh-search" }, [
						h("span", { class: "mh-search__icon", innerHTML: icon("search") }),
						h("span", { class: "sr-only" }, __("Search the questions")),
						h("input", {
							type: "search",
							class: "mh-search__input",
							placeholder: __("Search the questions"),
							value: query.value,
							onInput: (e) => (query.value = e.target.value),
						}),
					]),
					categories.value.length > 1
						? h(
								"div",
								{ class: "mh-chips", role: "group", "aria-label": __("Category") },
								["", ...categories.value].map((c) =>
									h(
										"button",
										{
											key: c || "all",
											type: "button",
											class: ["mh-chip", category.value === c && "is-on"],
											"aria-pressed": String(category.value === c),
											onClick: () => (category.value = c),
										},
										c ? __(c) : __("All"),
									),
								),
						  )
						: null,
				]),
				shown.value.length
					? h(
							"div",
							{ class: "mh-faq__list" },
							shown.value.map((r) =>
								h("details", { key: r.name, class: "mh-faq__item" }, [
									h("summary", { class: "mh-faq__question" }, [
										h("span", {}, r.question),
										r.category ? h("span", { class: "mh-faq__cat" }, __(r.category)) : null,
									]),
									h("div", { class: "mh-faq__answer" }, [
										h("div", { innerHTML: r.answer || "" }),
										r.doctype
											? h("button", { type: "button", class: "mh-link", onClick: () => openDoc(r.doctype, r.name) }, __("Edit this answer"))
											: null,
									]),
								]),
							),
					  )
					: quiet(__("No question matches “{0}”.", [query.value])),
			]);
		};
	},
};

// On and off switches, each saved as soon as it is flipped through the section's method.
function SwitchesSection(s) {
	return [
		h(
			"ul",
			{ class: "mh-switches" },
			s.rows.map((r) => {
				const key = `switch:${r.field}`;
				return h(
					"li",
					{ key: r.field },
					h(
						"button",
						{
							type: "button",
							role: "switch",
							"aria-checked": String(!!r.on),
							class: ["mh-switch", r.on && "is-on"],
							disabled: !s.can_edit || !!busy[key],
							onClick: () => flip(s, r),
						},
						[
							h("span", { class: "mh-switch__track", "aria-hidden": "true" }, h("span", { class: "mh-switch__thumb" })),
							h("span", { class: "mh-switch__text" }, [
								h("span", { class: "mh-switch__label" }, r.label),
								r.hint ? h("span", { class: "mh-switch__hint" }, r.hint) : null,
							]),
							h("span", { class: "mh-switch__state" }, r.on ? __("On") : __("Off")),
						],
					),
				);
			}),
		),
	];
}

async function flip(s, r) {
	const key = `switch:${r.field}`;
	busy[key] = true;
	try {
		const res = await shell.xcall(s.method, { field: r.field, on: r.on ? 0 : 1 });
		r.on = res.on;
		shell.alert(
			res.on ? __("{0} turned on", [r.label]) : __("{0} turned off", [r.label]),
			res.on ? "green" : "orange",
		);
	} catch (err) {
		shell.alert(err.message || String(err), "red");
	} finally {
		busy[key] = false;
	}
}

const SECTIONS = {
	switches: SwitchesSection,
	list: ListSection,
	progress: ProgressSection,
	bars: BarsSection,
	days: DaysSection,
	checklist: ChecklistSection,
};

function renderSection(s) {
	const id = `mh-${s.key}`;
	let body;
	if (s.kind === "chart") body = h(ChartSection, { s });
	else if (s.kind === "faq") body = h(FaqSection, { s });
	else body = (SECTIONS[s.kind] || ListSection)(s);
	return h(
		"section",
		{ key: s.key, class: ["mh-block", `mh-block--${s.kind}`, s.card && "mh-block--card"], "aria-labelledby": id },
		[
			heading(id, s.title, s.count !== undefined ? h("span", { class: "mh-block__count" }, number(s.count)) : null),
			s.note ? h("p", { class: "mh-block__note" }, s.note) : null,
			body,
			s.more ? h("p", { class: "mh-block__more" }, seeAll(s.more)) : null,
		],
	);
}

// --- Every list in the module -------------------------------------------------------------

function Links(items) {
	return h("nav", { class: "mh-block mh-links-block", "aria-labelledby": "mh-links" }, [
		heading("mh-links", __("In this module")),
		h(
			"ul",
			{ class: "mh-links" },
			items.map((l) =>
				h("li", { key: l.doctype, class: "mh-tile" }, [
					h("button", { type: "button", class: "mh-tile__open", onClick: () => openLink(l) }, [
						h("span", { class: "mh-tile__icon", innerHTML: icon(l.icon) }),
						h("span", { class: "mh-tile__label" }, l.label),
						l.count !== null && l.count !== undefined ? h("span", { class: "mh-tile__count" }, number(l.count)) : h("span", { class: "mh-tile__count mh-tile__count--settings" }, __("Settings")),
					]),
					l.can_create
						? h(
								"button",
								{
									type: "button",
									class: "mh-tile__new",
									title: __("New {0}", [l.label]),
									"aria-label": __("New {0}", [l.label]),
									onClick: () => shell.newDoc(l.doctype),
								},
								h("span", { innerHTML: icon("plus") }),
						  )
						: null,
				]),
			),
		),
	]);
}

// --- Page ---------------------------------------------------------------------------------

function makeApp(options) {
	return {
		setup() {
			const state = reactive({ data: null, loading: true, error: "" });

			async function load() {
				state.error = "";
				try {
					state.data = await shell.xcall(options.method, options.args || {}, "GET");
				} catch (err) {
					state.error = err.message || String(err);
					// A page that reads again keeps what it shows, and says itself that the read failed.
					if (options.keepOnError && state.data) {
						state.error = "";
						throw err;
					}
				} finally {
					state.loading = false;
				}
			}

			onMounted(load);
			options.reload = load;

			return () => {
				if (state.loading) return h("div", { class: "mh-status" }, __("Opening {0}…", [options.title || ""]));
				if (state.error)
					return h("div", { class: "mh-status mh-status--error" }, [
						h("p", {}, __("This page could not load: {0}", [state.error])),
						h("button", { type: "button", class: "btn btn-default btn-sm", onClick: load }, __("Try again")),
					]);
				const d = state.data;
				const main = d.sections.filter((s) => (s.area || "main") === "main");
				const side = d.sections.filter((s) => s.area === "side");
				const full = d.sections.filter((s) => s.area === "full");
				const attention = d.attention.length ? h(Attention, { items: d.attention }) : null;

				return h("div", { class: "mh" }, [
					h(Header, { data: d }),
					side.length
						? h("div", { class: "mh-columns" }, [
								h("div", { class: "mh-col" }, [attention, ...main.map(renderSection)]),
								h("div", { class: "mh-col mh-col--side" }, side.map(renderSection)),
						  ])
						: h("div", { class: "mh-col" }, [attention, ...main.map(renderSection)]),
					...full.map(renderSection),
					d.links.length ? Links(d.links) : null,
				]);
			};
		},
	};
}

// Load the stylesheet once per page open, so an edited file shows without a hard refresh.
// Resolves once it has loaded (or failed), so the page never draws, and the chart never reads
// its colour, before the module's ink is known.
function ensureStyles(version) {
	const id = "mit-module-home-css";
	const existing = document.getElementById(id);
	if (existing?.dataset.version === String(version)) return existing._loaded || Promise.resolve();
	existing?.remove();
	const link = document.createElement("link");
	link.id = id;
	link.rel = "stylesheet";
	link.dataset.version = String(version);
	link.href = `/assets/missionsit/css/module_home.css?v=${version}`;
	link._loaded = new Promise((resolve) => {
		link.onload = resolve;
		link.onerror = resolve;
	});
	document.head.appendChild(link);
	return link._loaded;
}

/**
 * Mount a module home into *target*.
 *
 * options.method   the page's whitelisted get_home method
 * options.module   the page name, which picks the module's accent colour
 * options.title    the module's name, for the loading line
 * options.version  cache-buster for the stylesheet
 * options.args     what to send with the method, if anything
 * options.shell    what the page around the Home does for it, when that page is not the desk (see DESK);
 *                  such a page brings the stylesheet itself
 * options.keepOnError  let reload() fail, and keep what the page shows, when a later read fails
 */
export function mount(target, options) {
	const el = typeof target === "string" ? document.querySelector(target) : target;
	el.classList.add("mit-module-home", `mit-module-home--${options.module}`);
	shell = options.shell || DESK;
	const app = createApp(makeApp(options));
	if (options.shell) {
		app.mount(el);
		return { app, ready: Promise.resolve(), reload: () => options.reload?.() };
	}
	const ready = ensureStyles(options.version || Date.now()).then(() => app.mount(el));
	return { app, ready, reload: () => options.reload?.() };
}
