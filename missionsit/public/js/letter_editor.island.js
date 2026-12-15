// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).
//
// Letter editor — one Vue 3 island shared by every doctype that writes letters (Prayer Letter, Email Campaign
// and any doctype added in Correspondence Editor). The writer stacks blocks on the left and sees the letter on
// the right, as email, PDF or web page, exactly as the server renders it. Blocks are written back into the
// form's own table, so the form's Save, permissions and history work as for any other field. Vue is pulled
// from esm.sh so no build step is needed, the same as the other islands.

import { createApp, h, reactive, ref, onMounted, watch } from "https://esm.sh/vue@3.5.13";

const API = "missionsit.mit_correspondence.doctype.mit_correspondence_editor.mit_correspondence_editor";
const FIELDS = ["block_type", "heading", "content", "image", "image_2", "caption", "items", "button_label", "button_url"];
const LABELS = {
	Heading: __("Heading"),
	Text: __("Text"),
	Image: __("Photo"),
	"Two Images": __("Two Photos"),
	"Prayer Requests": __("Prayer Requests"),
	Praises: __("Praises"),
	Quote: __("Quote"),
	Button: __("Button"),
	Divider: __("Divider"),
};
const OUTPUTS = { email: __("Email"), pdf: __("PDF"), web: __("Web") };

let keySeq = 0;
const blank = (type) => ({ _key: ++keySeq, block_type: type, ...Object.fromEntries(FIELDS.slice(1).map((f) => [f, ""])) });
const fromRow = (row) => ({ _key: ++keySeq, ...Object.fromEntries(FIELDS.map((f) => [f, row[f] || ""])) });

// --- Styles -----------------------------------------------------------------------------------------------

const CSS = `
.mit-letter-editor-field > *:not(.mit-letter-editor-host) { display: none !important; }
.mle { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 20px; align-items: start; }
@media (max-width: 1199px) { .mle { grid-template-columns: minmax(0, 1fr); } }
.mle-col { display: flex; flex-direction: column; gap: 12px; }
.mle-card { border: 1px solid var(--border-color); border-radius: var(--border-radius-lg); background: var(--card-bg); padding: 12px 14px; }
.mle-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.mle-type { font-weight: 600; font-size: var(--text-sm); color: var(--text-color); }
.mle-tools { display: flex; gap: 4px; }
.mle-tools .btn { padding: 2px 8px; }
.mle-grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.mle-gap { margin-top: 8px; }
.mle-img { display: flex; flex-direction: column; gap: 6px; }
.mle-img img, .mle-img .mle-noimg { width: 100%; height: 120px; object-fit: cover; border-radius: var(--border-radius); }
.mle-noimg { display: flex; align-items: center; justify-content: center; border: 1px dashed var(--border-color); color: var(--text-muted); font-size: var(--text-sm); }
.mle-rich .control-label, .mle-rich .help-box { display: none; }
.mle-rich .ql-editor { min-height: 110px; }
.mle-add { border: 1px dashed var(--border-color); border-radius: var(--border-radius-lg); padding: 10px 12px; }
.mle-add .btn { margin: 3px 4px 3px 0; }
.mle-muted { color: var(--text-muted); font-size: var(--text-sm); }
.mle-chip { display: inline-block; margin: 2px 4px 2px 0; padding: 1px 8px; border-radius: 10px; background: var(--subtle-fg); font-family: var(--font-stack-monospace, monospace); font-size: var(--text-xs); cursor: pointer; }
.mle-preview { position: sticky; top: 70px; border: 1px solid var(--border-color); border-radius: var(--border-radius-lg); overflow: hidden; background: var(--card-bg); }
.mle-bar { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 8px 10px; border-bottom: 1px solid var(--border-color); }
.mle-bar .btn-group .btn { padding: 2px 10px; }
.mle-frame { width: 100%; height: 760px; border: 0; background: #f4f4f5; display: block; }
.mle-banner { background: var(--subtle-accent); border-radius: var(--border-radius-lg); padding: 10px 12px; display: flex; align-items: center; justify-content: space-between; gap: 10px; }
`;

function addStyles() {
	if (document.getElementById("mit-letter-editor-css")) return;
	const style = document.createElement("style");
	style.id = "mit-letter-editor-css";
	style.textContent = CSS;
	document.head.appendChild(style);
}

// --- Small components -------------------------------------------------------------------------------------

const input = (value, onInput, placeholder, readonly, extra = {}) =>
	h("input", {
		class: "form-control",
		value,
		placeholder,
		disabled: readonly,
		onInput: (e) => onInput(e.target.value),
		...extra,
	});

const textarea = (value, onInput, placeholder, readonly, rows = 4) =>
	h("textarea", {
		class: "form-control",
		rows,
		value,
		placeholder,
		disabled: readonly,
		onInput: (e) => onInput(e.target.value),
	});

// The desk's own Text Editor control (Quill), so formatting and sanitizing match every other field.
const RichText = {
	props: ["modelValue", "readonly"],
	emits: ["update:modelValue"],
	setup(props, { emit }) {
		const el = ref(null);
		onMounted(() => {
			const control = frappe.ui.form.make_control({
				parent: el.value,
				df: { fieldtype: "Text Editor", fieldname: "mle_content", label: "", read_only: props.readonly ? 1 : 0 },
				render_input: true,
			});
			control.set_value(props.modelValue || "");
			const changed = frappe.utils.debounce(() => emit("update:modelValue", control.get_value() || ""), 300);
			control.quill?.on("text-change", changed);
		});
		return () => h("div", { ref: el, class: "mle-rich" });
	},
};

const ImagePick = {
	props: ["modelValue", "readonly", "frm"],
	emits: ["update:modelValue"],
	setup(props, { emit }) {
		const pick = () =>
			new frappe.ui.FileUploader({
				allow_multiple: false,
				make_attachments_public: true,
				restrictions: { allowed_file_types: ["image/*"] },
				...(props.frm.is_new() ? {} : { doctype: props.frm.doctype, docname: props.frm.doc.name }),
				on_success: (file) => emit("update:modelValue", file.file_url),
			});
		return () =>
			h("div", { class: "mle-img" }, [
				props.modelValue
					? h("img", { src: props.modelValue, alt: "" })
					: h("div", { class: "mle-noimg" }, __("No photo")),
				props.readonly
					? null
					: h("div", { class: "mle-tools" }, [
							h("button", { class: "btn btn-xs btn-default", type: "button", onClick: pick },
								props.modelValue ? __("Replace photo") : __("Upload photo")),
							props.modelValue
								? h("button", { class: "btn btn-xs btn-link text-muted", type: "button",
										onClick: () => emit("update:modelValue", "") }, __("Remove"))
								: null,
						]),
			]);
	},
};

function blockBody(block, ctx) {
	const { readonly, frm } = ctx;
	const set = (field) => (value) => (block[field] = value);
	const rich = (placeholder) =>
		h(RichText, { key: `rich-${block._key}`, modelValue: block.content, readonly, placeholder,
			"onUpdate:modelValue": set("content") });
	switch (block.block_type) {
		case "Heading":
			return [input(block.heading, set("heading"), __("Section heading"), readonly)];
		case "Text":
			return [rich()];
		case "Quote":
			return [rich(), h("div", { class: "mle-gap" }, input(block.caption, set("caption"), __("Reference, e.g. Philippians 4:6"), readonly))];
		case "Image":
			return [
				h(ImagePick, { modelValue: block.image, readonly, frm, "onUpdate:modelValue": set("image") }),
				h("div", { class: "mle-gap" }, input(block.caption, set("caption"), __("Caption (optional)"), readonly)),
			];
		case "Two Images":
			return [
				h("div", { class: "mle-grid2" }, [
					h(ImagePick, { modelValue: block.image, readonly, frm, "onUpdate:modelValue": set("image") }),
					h(ImagePick, { modelValue: block.image_2, readonly, frm, "onUpdate:modelValue": set("image_2") }),
				]),
				h("div", { class: "mle-gap" }, input(block.caption, set("caption"), __("Caption (optional)"), readonly)),
			];
		case "Prayer Requests":
		case "Praises":
			return [
				input(block.heading, set("heading"),
					block.block_type === "Praises" ? __("Praise God for") : __("Please pray for"), readonly),
				h("div", { class: "mle-gap" }, textarea(block.items, set("items"), __("One item per line"), readonly)),
			];
		case "Button":
			return [
				h("div", { class: "mle-grid2" }, [
					input(block.button_label, set("button_label"), __("Button text, e.g. Give"), readonly),
					input(block.button_url, set("button_url"), "https://…", readonly, { type: "url" }),
				]),
			];
		case "Divider":
			return [h("div", { class: "mle-muted" }, __("A thin line between sections."))];
		default:
			return [];
	}
}

// --- Editor -----------------------------------------------------------------------------------------------

const Editor = {
	props: ["frm", "config", "api"],
	setup(props) {
		const { frm, config } = props;
		const field = config.blocks_field;
		const readonly = !frm.perm?.[0]?.write || frm.doc.docstatus > 0;
		const state = reactive({ blocks: (frm.doc[field] || []).map(fromRow) });
		const mode = ref(config.outputs[0] || "email");
		const html = ref("");
		const loading = ref(false);
		let syncing = false;

		const writeBack = () => {
			if (readonly) return;
			syncing = true;
			frm.clear_table(field);
			state.blocks.forEach((block) =>
				frm.add_child(field, Object.fromEntries(FIELDS.map((f) => [f, block[f] || ""]))),
			);
			frm.dirty();
			syncing = false;
		};

		let previewSeq = 0;
		const refreshPreview = () => {
			const seq = ++previewSeq;
			loading.value = true;
			frappe
				.call({ method: `${API}.preview`, args: { doctype: frm.doctype, doc: frm.doc, mode: mode.value } })
				.then((r) => seq === previewSeq && (html.value = r.message || ""))
				.always(() => seq === previewSeq && (loading.value = false));
		};

		const later = frappe.utils.debounce(() => {
			writeBack();
			refreshPreview();
		}, 400);
		watch(() => JSON.stringify(state.blocks), () => !syncing && later());
		watch(mode, refreshPreview);
		onMounted(refreshPreview);

		props.api.flush = () => writeBack();

		const add = (type) => state.blocks.push(blank(type));
		const move = (i, dir) => {
			const j = i + dir;
			if (j < 0 || j >= state.blocks.length) return;
			const [block] = state.blocks.splice(i, 1);
			state.blocks.splice(j, 0, block);
		};
		const remove = (i) => state.blocks.splice(i, 1);
		const legacy = config.legacy_field && frm.doc[config.legacy_field];
		const convert = () => {
			const block = blank("Text");
			block.content = frm.doc[config.legacy_field];
			state.blocks.push(block);
			frm.toggle_display(config.legacy_field, false);
		};

		const pdf = () => {
			if (frm.is_new()) return frappe.msgprint(__("Save the letter first."));
			if (frm.is_dirty()) frappe.show_alert({ message: __("The PDF shows the letter as last saved."), indicator: "orange" });
			window.open(
				`/api/method/${API}.download_pdf?doctype=${encodeURIComponent(frm.doctype)}&name=${encodeURIComponent(frm.doc.name)}`,
				"_blank",
			);
		};

		return () =>
			h("div", { class: "mle" }, [
				// Left: the blocks
				h("div", { class: "mle-col" }, [
					!state.blocks.length && legacy && !readonly
						? h("div", { class: "mle-banner" }, [
								h("span", { class: "mle-muted" }, __("This letter was written before the editor.")),
								h("button", { class: "btn btn-xs btn-primary", type: "button", onClick: convert },
									__("Use it as the first block")),
							])
						: null,
					config.merge_fields.length && !readonly
						? h("div", { class: "mle-muted" }, [
								__("Filled in for each recipient (click to copy): "),
								...config.merge_fields.map((name) =>
									h("span", { class: "mle-chip", title: __("Copy"),
										onClick: () => frappe.utils.copy_to_clipboard(`{${name}}`) }, `{${name}}`),
								),
							])
						: null,
					...state.blocks.map((block, i) =>
						h("div", { class: "mle-card", key: block._key }, [
							h("div", { class: "mle-head" }, [
								h("span", { class: "mle-type" }, LABELS[block.block_type] || block.block_type),
								readonly
									? null
									: h("div", { class: "mle-tools" }, [
											h("button", { class: "btn btn-xs btn-default", type: "button", disabled: i === 0,
												title: __("Move up"), onClick: () => move(i, -1) }, "↑"),
											h("button", { class: "btn btn-xs btn-default", type: "button",
												disabled: i === state.blocks.length - 1, title: __("Move down"),
												onClick: () => move(i, 1) }, "↓"),
											h("button", { class: "btn btn-xs btn-link text-danger", type: "button",
												onClick: () => remove(i) }, __("Remove")),
										]),
							]),
							...blockBody(block, { readonly, frm }),
						]),
					),
					readonly
						? null
						: h("div", { class: "mle-add" }, [
								h("div", { class: "mle-muted" }, __("Add a block")),
								...config.block_types.map((type) =>
									h("button", { class: "btn btn-xs btn-default", type: "button", onClick: () => add(type) },
										`+ ${LABELS[type] || type}`),
								),
							]),
				]),
				// Right: the letter as it will go out
				h("div", { class: "mle-preview" }, [
					h("div", { class: "mle-bar" }, [
						h("div", { class: "btn-group" },
							config.outputs.map((m) =>
								h("button", { type: "button", class: `btn btn-xs ${mode.value === m ? "btn-primary" : "btn-default"}`,
									onClick: () => (mode.value = m) }, OUTPUTS[m]),
							),
						),
						h("div", { class: "mle-tools" }, [
							loading.value ? h("span", { class: "mle-muted" }, __("Updating…")) : null,
							config.outputs.includes("pdf")
								? h("button", { class: "btn btn-xs btn-default", type: "button", onClick: pdf }, __("Download PDF"))
								: null,
							frm.doc.publish_on_web && !frm.is_new()
								? h("a", { class: "btn btn-xs btn-default", target: "_blank",
										href: `/letter/${encodeURIComponent(frm.doc.name)}` }, __("View online"))
								: null,
						]),
					]),
					h("iframe", { class: "mle-frame", sandbox: "allow-same-origin allow-popups", srcdoc:
						mode.value === "web"
							? `<html><body style="margin:0;padding:24px;background:#fff">${html.value}</body></html>`
							: html.value }),
				]),
			]);
	},
};

// --- Mount ------------------------------------------------------------------------------------------------

export function mount(el, { frm, config }) {
	addStyles();
	const api = { flush() {} };
	const app = createApp({ render: () => h(Editor, { frm, config, api }) });
	app.mount(el);
	return {
		flush: () => api.flush(),
		unmount: () => app.unmount(),
	};
}
