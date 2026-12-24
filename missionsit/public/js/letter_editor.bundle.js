// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).
//
// Letter editor: one Vue 3 screen shared by every doctype that writes letters (Prayer Letter, Email Campaign
// and any doctype added in the Configs Editor). Edit draws the letter as it will look and lets the writer
// type straight onto it, like Frappe Builder; Preview shows the letter as email, PDF or web page, exactly as
// the server renders it. Blocks are written back into the form's own table, so the form's Save, permissions
// and history work as for any other field.
//
// The page in Edit copies the sizes and colors of templates/letter.html and blocks.html. Change both together.
//
// This is a Frappe bundle: `bench build` compiles in the Vue that Frappe ships, and the site serves it from
// /assets, so the editor needs no outside website. letter_editor.js loads it with frappe.require when a
// letter form opens, and calls missionsit.letter_editor.mount.

import { createApp, h, inject, provide, reactive, ref, nextTick, onMounted, onUpdated, onBeforeUnmount, watch } from "vue";

const API = "missionsit.mit_configs.editor.api";
const FIELDS = [
	"block_type", "heading", "content", "html", "image", "image_2", "image_3", "align", "caption", "items", "percent",
	"button_label", "button_url",
];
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
	"Three Photos": __("Three Photos"),
	"Photo & Text": __("Photo & Text"),
	Scripture: __("Scripture"),
	Callout: __("Callout"),
	"By the Numbers": __("By the Numbers"),
	Schedule: __("Schedule"),
	Goal: __("Goal"),
	Video: __("Video"),
	"Sign-off": __("Sign-off"),
	Spacer: __("Spacer"),
	HTML: __("HTML"),
};
const ICONS = {
	Heading: "H",
	Text: "¶",
	Image: "▣",
	"Two Images": "▣▣",
	"Prayer Requests": "☰",
	Praises: "★",
	Quote: "❝",
	Button: "▭",
	Divider: "─",
	"Three Photos": "▣▣▣",
	"Photo & Text": "▣≡",
	Scripture: "✝",
	Callout: "!",
	"By the Numbers": "#",
	Schedule: "▦",
	Goal: "▰",
	Video: "▶",
	"Sign-off": "✍",
	Spacer: "↕",
	HTML: "</>",
};
// The same links renderer.py turns into a thumbnail.
const YOUTUBE = /(?:youtube\.com\/(?:watch\?(?:.*&)?v=|embed\/|shorts\/)|youtu\.be\/)([\w-]{11})/;
const videoThumbnail = (url) => {
	const match = YOUTUBE.exec(url || "");
	return match ? `https://img.youtube.com/vi/${match[1]}/hqdefault.jpg` : "";
};
const OUTPUTS = { email: __("Email"), pdf: __("PDF"), print: __("Print"), web: __("Web"), sms: __("SMS") };
const OUTPUT_ORDER = ["email", "pdf", "print", "sms", "web"];
// Characters a phone sends in the plain alphabet (GSM 7-bit); any other character makes every message shorter.
const GSM = /^[\n\r A-Za-z0-9@£$¥èéùìòÇØøÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ!"#¤%&'()*+,\-./:;<=>?¡ÄÖÑÜ§¿äöñüà^{}\\[~\]|€]*$/;
const smsCount = (text) => {
	const plain = GSM.test(text);
	const [one, many] = plain ? [160, 153] : [70, 67];
	const length = text.length + (plain ? text.replace(/[^\^{}\\[~\]|€]/g, "").length : 0); // these take the room of two
	return { plain, messages: length <= one ? 1 : Math.ceil(length / many) };
};

let keySeq = 0;
const blank = (type) => ({ _key: ++keySeq, block_type: type, ...Object.fromEntries(FIELDS.slice(1).map((f) => [f, ""])) });
const fromRow = (row) => ({ _key: ++keySeq, ...Object.fromEntries(FIELDS.map((f) => [f, row[f] || ""])) });

// --- Styles -----------------------------------------------------------------------------------------------

const SANS = "Arial, Helvetica, sans-serif";
const SERIF = "Georgia, 'Times New Roman', serif";

const CSS = `
.mit-letter-editor-field > *:not(.mit-letter-editor-host) { display: none !important; }
.mle { display: flex; flex-direction: column; gap: 12px; }
.mle-top { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 8px; }
.mle-top .btn-group .btn { padding: 3px 14px; }
.mle-top-left { justify-self: start; }
.mle-top-middle { justify-self: center; }
.mle-top-right { justify-self: end; display: flex; align-items: center; gap: 8px; }
.mle-tools { display: flex; gap: 4px; align-items: center; }
.mle-col { display: flex; flex-direction: column; gap: 12px; }
.mle-muted { color: var(--text-muted); font-size: var(--text-sm); }
.mle-chip { display: inline-block; margin: 2px 4px 2px 0; padding: 1px 8px; border-radius: 10px; background: var(--subtle-fg); font-family: var(--font-stack-monospace, monospace); font-size: var(--text-xs); cursor: pointer; }
.mle-banner { background: var(--subtle-accent); border-radius: var(--border-radius-lg); padding: 10px 12px; display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.mle-preview { border: 1px solid var(--border-color); border-radius: var(--border-radius-lg); overflow: hidden; background: var(--card-bg); }
.mle-sms { padding: 20px; text-align: center; }
.mle-phone { max-width: 340px; margin: 0 auto 12px; padding: 28px 16px; background: #f4f4f5; border: 1px solid var(--border-color);
	border-radius: 28px; text-align: left; }
.mle-bubble { display: inline-block; max-width: 100%; padding: 10px 14px; border-radius: 18px; background: #e5e5ea; color: #111111;
	font: 15px/1.4 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; white-space: pre-wrap; overflow-wrap: anywhere; }
.mle-sms-tools { justify-content: center; }
.mle-share { display: flex; flex-wrap: wrap; gap: 6px; }
.mle-qr svg { width: 240px; height: 240px; }
.mle-frame { width: 100%; height: 760px; border: 0; background: #f4f4f5; display: block; }

.mle-canvas { background: #f4f4f5; border-radius: var(--border-radius-lg); padding: 20px 12px; overflow-x: auto; }
/* A page smaller than a letter (bulletin insert, prayer card) is drawn at its print shape, in design pixels. */
.mle-page.mle-sized { position: relative; max-width: none; border-radius: 0; }
.mle-page-end { position: absolute; left: -10px; right: -10px; border-top: 2px dashed #f87171; padding-top: 2px;
	font: 11px ${SANS}; color: #dc2626; text-align: right; pointer-events: none; }
.mle-page-end span { background: #ffffff; }
.mle-page-end.mle-end-above { border-top: 0; border-bottom: 2px dashed #f87171; padding: 0 0 2px; transform: translateY(-100%); }
/* A card's back, and the give link's QR code in the corner of any small page: as face.html prints them. */
.mle-cardback .mle-body { padding: 14px; }
.mle-cardback.mle-beside .mle-body { padding-right: 108px; }
.mle-cardback .mle-list > .mle-block:first-child > :not(.mle-bar) { margin-top: 0; }
.mle-sized .mle-btnbox { margin: 20px 0; }
.mle-sized .mle-btnbox, .mle-sized .mle-paperlink { min-height: 88px; }
.mle-corner { position: absolute; display: flex; align-items: center; justify-content: flex-end; gap: 10px; text-align: right;
	font-family: ${SANS}; background: rgba(255, 255, 255, 0.85); }
.mle-corner-column { flex-direction: column; align-items: flex-end; gap: 6px; }
.mle-corner img { flex: none; display: block; }
.mle-corner b { display: block; font-size: 15px; line-height: 1.2; margin: 0 0 4px; }
.mle-corner span { display: block; font-size: 12px; line-height: 1.2; color: #52525b; word-break: break-all; }
.mle-cardback .mle-corner b { font-size: 11px; }
.mle-cardback .mle-corner span { font-size: 9px; }
.mle-side-label { font: 600 11px ${SANS}; letter-spacing: 1px; text-transform: uppercase; color: #71717a; text-align: center; margin: 0 0 6px; }
.mle-side-label + .mle-page { margin-bottom: 20px; }
.mle-front { display: flex; flex-direction: column; overflow: hidden; }
.mle-front.mle-front-wide { flex-direction: row; }
.mle-front-photo { flex: 0 0 55%; min-height: 0; overflow: hidden; }
.mle-front-wide .mle-front-photo { flex-basis: 48%; }
.mle-front-photo .mle-shot, .mle-front-photo .mle-shot img { width: 100%; height: 100%; object-fit: cover; border-radius: 0; }
.mle-front-photo .mle-shot-empty { height: 100%; border-radius: 0; }
.mle-front-words { flex: 1; min-width: 0; display: flex; flex-direction: column; justify-content: center; align-items: center;
	text-align: center; padding: 0 8%; font-family: ${SANS}; }
.mle-front-words img { height: 40px; width: auto; margin: 0 auto 10px; }
.mle-front-name { font-weight: bold; line-height: 1.15; margin: 0; }
.mle-front-rule { width: 48px; height: 3px; margin: 12px auto; }
.mle-front .mle-front-tag { line-height: 1.35; color: #3f3f46; }
.mle-page { max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 8px; color: #27272a;
	letter-spacing: normal; font-family: ${SERIF}; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08); }
.mle-page .mle-sans { font-family: ${SANS}; }
.mle-masthead { padding: 24px 32px 8px; text-align: center; }
.mle-masthead img { height: 56px; width: auto; display: block; margin: 0 auto 8px; }
.mle-org { font: 13px ${SANS}; letter-spacing: 1px; text-transform: uppercase; color: #71717a; margin: 0; }
.mle-coverbox { padding: 16px 32px 0; }
.mle-titlebox { padding: 24px 32px 4px; }
.mle-page .mle-in.mle-title { font: bold 28px/1.25 ${SANS}; color: #18181b; }
.mle-date { font: 14px ${SANS}; color: #71717a; margin: 6px 0 0; }
.mle-body { padding: 8px 32px 8px; }
.mle-list { display: flex; flex-direction: column; }

.mle-page .mle-in { display: block; width: 100%; border: 0; outline: 0; box-shadow: none; background: transparent;
	padding: 0; margin: 0; font: inherit; color: inherit; letter-spacing: inherit; text-transform: inherit;
	text-align: inherit; resize: none; overflow: hidden; border-radius: 3px; }
.mle-page .mle-in::placeholder { color: #a1a1aa; opacity: 1; }
.mle-page .mle-in:not([readonly]):hover, .mle-page .mle-in:not([readonly]):focus { background: rgba(59, 130, 246, 0.07); }

.mle-block { position: relative; border-radius: 4px; outline: 1px dashed transparent; outline-offset: 6px; }
.mle-edit .mle-block:hover, .mle-edit .mle-block:focus-within { outline-color: #a1a1aa; }
.mle-bar { position: absolute; top: -18px; right: -8px; z-index: 5; display: none; align-items: center; gap: 1px;
	background: #ffffff; border: 1px solid #e4e4e7; border-radius: 6px; box-shadow: 0 1px 4px rgba(0, 0, 0, 0.12);
	padding: 2px 4px; font: 12px ${SANS}; color: #3f3f46; }
.mle-block:hover > .mle-bar, .mle-block:focus-within > .mle-bar { display: flex; }
.mle-bar .mle-kind { color: #71717a; padding: 0 6px 0 2px; }
.mle-bar button { border: 0; background: transparent; color: inherit; font: inherit; padding: 2px 6px; border-radius: 4px; cursor: pointer; }
.mle-bar button:hover:not(:disabled) { background: #f4f4f5; }
.mle-bar button:disabled { opacity: 0.35; cursor: default; }
.mle-bar .mle-del:hover { color: #dc2626; }
.mle-grip { cursor: grab; color: #a1a1aa; padding: 0 4px; user-select: none; }
.mle-grip:active { cursor: grabbing; }
.mle-ghost { opacity: 0.4; }

.mle-h2 { font: bold 22px/1.3 ${SANS}; margin: 28px 0 8px; }
.mle-text { font-size: 17px; line-height: 1.6; margin: 0 0 16px; }
.mle-quote { margin: 22px 0; padding: 4px 0 4px 18px; border-left: 3px solid; }
.mle-quote .mle-rich { font-size: 19px; line-height: 1.5; font-style: italic; color: #3f3f46; }
.mle-cap { font: 13px ${SANS}; color: #71717a; margin-top: 6px; }
.mle-quote .mle-cap { margin-top: 8px; }
.mle-photo { margin: 18px 0; }
.mle-photo .mle-cap { text-align: center; }
.mle-pair { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.mle-shot { position: relative; }
.mle-shot img { width: 100%; height: auto; display: block; border-radius: 6px; }
.mle-shot-empty { height: 220px; border: 2px dashed #d4d4d8; border-radius: 6px; display: flex; align-items: center;
	justify-content: center; color: #71717a; font: 14px ${SANS}; cursor: pointer; background: #fafafa; }
.mle-pair .mle-shot-empty { height: 160px; }
.mle-coverbox .mle-shot-empty { height: 56px; }
.mle-shot-empty:hover { border-color: #a1a1aa; color: #3f3f46; }
.mle-shot-tools { position: absolute; top: 8px; left: 8px; display: none; gap: 4px; }
.mle-shot:hover .mle-shot-tools { display: flex; }
.mle-shot-tools button { font: 12px ${SANS}; background: rgba(0, 0, 0, 0.65); color: #ffffff; border: 0; border-radius: 4px; padding: 4px 8px; cursor: pointer; }
.mle-listbox { margin: 22px 0; padding: 16px 20px; border-left: 4px solid; }
.mle-listhead { font: bold 13px ${SANS}; letter-spacing: 1px; text-transform: uppercase; margin: 0 0 10px; }
.mle-item { display: flex; gap: 8px; font-size: 16px; line-height: 1.5; margin: 0 0 6px; }
.mle-btnbox { margin: 24px 0; text-align: center; }
.mle-btn { display: inline-block; border-radius: 6px; padding: 12px 28px; font: bold 16px ${SANS}; color: #ffffff; }
.mle-page .mle-btn .mle-in { field-sizing: content; min-width: 4ch; text-align: center; }
.mle-page .mle-btn .mle-in::placeholder { color: rgba(255, 255, 255, 0.75); }
.mle-page .mle-btn .mle-in:hover, .mle-page .mle-btn .mle-in:focus { background: rgba(255, 255, 255, 0.15); }
.mle-url { font: 12px ${SANS}; color: #71717a; max-width: 360px; margin: 8px auto 0; text-align: center; }
.mle-divider { padding: 14px 0; }
.mle-divider div { border-top: 1px solid #e4e4e7; }

.mle-rich .control-label, .mle-rich .help-box { display: none; }
.mle-page .mle-rich .form-group, .mle-page .mle-rich .frappe-control { margin: 0; font: inherit; letter-spacing: inherit; }
.mle-page .mle-rich .ql-toolbar { display: none; font-family: ${SANS}; font-style: normal; background: #ffffff;
	border: 1px solid #e4e4e7 !important; border-radius: 6px; margin-bottom: 6px; }
.mle-block:focus-within .mle-rich .ql-toolbar { display: block; }
.mle-page .mle-rich .ql-container { border: 0 !important; background: transparent !important; font: inherit; }
.mle-page .mle-rich .ql-editor { padding: 0; min-height: 1.6em; max-height: none; font: inherit; color: inherit !important;
	line-height: inherit; background: transparent !important; border-radius: 3px; height: auto; resize: none; }
.mle-page .mle-rich .ql-editor:hover, .mle-page .mle-rich .ql-editor:focus { background: rgba(59, 130, 246, 0.07) !important; }
.mle-page .mle-rich .ql-editor p { margin: 0 0 1em; }
.mle-page .mle-rich .ql-editor p:last-child { margin-bottom: 0; }

.mle-trio { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.mle-trio .mle-shot-empty { height: 120px; font-size: 12px; }
.mle-pt { display: flex; gap: 16px; margin: 18px 0; align-items: flex-start; }
.mle-pt.mle-pt-right { flex-direction: row-reverse; }
.mle-pt-photo { flex: 0 0 40%; min-width: 0; }
.mle-pt-photo .mle-shot-empty { height: 150px; font-size: 12px; }
.mle-pt-photo .mle-cap { font-size: 12px; text-align: left; }
.mle-pt-text { flex: 1; min-width: 0; font-size: 16px; line-height: 1.6; }
.mle-h3 { font: bold 18px/1.3 ${SANS}; margin: 0 0 6px; }
.mle-scripture { margin: 26px 0; padding: 22px 28px; background: #f8fafc; border-top: 2px solid; border-bottom: 2px solid; text-align: center; }
.mle-scripture .mle-rich { font-size: 20px; line-height: 1.55; color: #18181b; }
.mle-page .mle-scripture .ql-editor { text-align: center; }
.mle-scr-ref { font: bold 12px ${SANS}; letter-spacing: 2px; text-transform: uppercase; margin-top: 12px; }
.mle-callout { margin: 22px 0; padding: 16px 20px; background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; }
.mle-callout-head { font: bold 16px ${SANS}; color: #92400e; margin-bottom: 6px; }
.mle-callout .mle-rich { font-size: 16px; line-height: 1.55; }
.mle-stats-head { font: bold 13px ${SANS}; letter-spacing: 1px; text-transform: uppercase; color: #71717a; text-align: center; margin: 22px 0 10px; }
.mle-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 8px; margin: 0 0 22px; }
.mle-stat { text-align: center; padding: 8px 4px; }
.mle-stat-num { font: bold 32px/1.1 ${SANS}; }
.mle-stat-label { font: 13px/1.4 ${SANS}; color: #52525b; margin-top: 4px; }
.mle-pair-add { border: 1px dashed #d4d4d8; border-radius: 6px; color: #71717a; font: 13px ${SANS}; background: transparent; cursor: pointer; padding: 6px 10px; }
.mle-pair-add:hover { border-color: #a1a1aa; color: #3f3f46; }
.mle-sched-head { font: bold 13px ${SANS}; letter-spacing: 1px; text-transform: uppercase; margin: 22px 0 8px; }
.mle-sched { margin: 0 0 22px; }
.mle-sched-row { display: flex; gap: 12px; padding: 8px 0; border-top: 1px solid #e4e4e7; }
.mle-sched-when { flex: 0 0 32%; font: bold 14px ${SANS}; color: #18181b; }
.mle-sched-where { flex: 1; font-size: 15px; color: #3f3f46; }
.mle-sched .mle-pair-add { margin-top: 6px; }
.mle-goal { margin: 22px 0; }
.mle-goal-head { font: bold 16px ${SANS}; color: #18181b; margin-bottom: 8px; }
.mle-goal-bar { height: 14px; background: #e4e4e7; border-radius: 6px; overflow: hidden; }
.mle-goal-bar div { height: 100%; border-radius: 6px; }
.mle-goal-line { display: flex; align-items: center; gap: 6px; font: 13px ${SANS}; color: #52525b; margin-top: 6px; }
.mle-page .mle-goal-line .mle-pct { width: 3.2em; flex: none; font-weight: bold; text-align: right; }
.mle-goal .mle-btn, .mle-video .mle-btn { padding: 10px 22px; font-size: 15px; margin-top: 12px; }
.mle-video { margin: 18px 0; text-align: center; }
.mle-video-thumb { position: relative; }
.mle-video-thumb img { width: 100%; display: block; border-radius: 6px; }
.mle-play { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; pointer-events: none; }
.mle-play span { width: 64px; height: 64px; border-radius: 50%; background: rgba(0, 0, 0, 0.6); color: #ffffff; font-size: 26px;
	display: flex; align-items: center; justify-content: center; }
.mle-signoff { display: flex; align-items: center; gap: 14px; margin: 24px 0 8px; }
.mle-avatar { flex: 0 0 64px; }
.mle-avatar .mle-shot img { width: 64px; height: 64px; border-radius: 50%; object-fit: cover; }
.mle-avatar .mle-shot-empty { width: 64px; height: 64px; border-radius: 50%; font-size: 11px; text-align: center; }
.mle-avatar .mle-shot-tools { top: auto; bottom: -28px; left: 0; }
.mle-signoff-text { flex: 1; min-width: 0; font-size: 17px; line-height: 1.5; }
.mle-signoff-name { font-size: 20px; font-style: italic; margin-top: 4px; }
.mle-spacer { height: 32px; border-radius: 4px; }
.mle-edit .mle-block:hover .mle-spacer, .mle-edit .mle-selected .mle-spacer { background: repeating-linear-gradient(45deg, #f4f4f5 0 6px, #ffffff 6px 12px); }
.mle-htmlframe { width: 100%; border: 0; display: block; min-height: 32px; }
.mle-html-empty { padding: 16px; text-align: center; color: #a1a1aa; font: 14px ${SANS}; border: 2px dashed #e4e4e7; border-radius: 6px; margin: 0 0 16px; }
.mle-code { font-family: var(--font-stack-monospace, monospace) !important; font-size: 12px !important; line-height: 1.5 !important; }
.mle-page textarea.mle-code { display: block; width: 100%; min-height: 140px; margin: 8px 0 16px; padding: 10px; border: 0; outline: 0;
	border-radius: 6px; background: #18181b; color: #e4e4e7; resize: vertical; }
.mle-grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }

.mle-sign { padding: 8px 32px 0; font-size: 17px; line-height: 1.6; }
.mle-give { padding: 24px 32px 0; text-align: center; }
.mle-foot { padding: 28px 32px; text-align: center; font: 12px/1.5 ${SANS}; color: #a1a1aa; white-space: pre-line; }
.mle-fixed { cursor: help; }
.mle-empty { margin: 12px 0; padding: 28px 12px; text-align: center; color: #a1a1aa; font: 14px ${SANS};
	border: 2px dashed #e4e4e7; border-radius: 6px; }
.mle-list { min-height: 48px; }
.mle-layout .mle-list { gap: 12px; }
.mle-card { border: 1px solid var(--border-color); border-radius: var(--border-radius-lg); background: var(--card-bg); padding: 12px 14px; }
.mle-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.mle-type { font-weight: 600; font-size: var(--text-sm); color: var(--text-color); }
.mle-layout .mle-tools .btn { padding: 2px 8px; }
.mle-grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.mle-img { display: flex; flex-direction: column; gap: 6px; }
.mle-img img, .mle-img .mle-noimg { width: 100%; height: 120px; object-fit: cover; border-radius: var(--border-radius); }
.mle-noimg { display: flex; align-items: center; justify-content: center; border: 1px dashed var(--border-color); color: var(--text-muted); font-size: var(--text-sm); }
.mle-layout .mle-rich .ql-editor { min-height: 110px; }
.mle-letterfields { max-width: 420px; }
.mle-formfield .form-group { margin-bottom: 4px; }
.mle-addrow { border: 1px dashed var(--border-color); border-radius: var(--border-radius-lg); padding: 10px 12px; }
.mle-addrow .btn { margin: 3px 4px 3px 0; }
.mle-block.mle-selected { outline: 2px solid #3b82f6; }
.mle-selected > .mle-bar { display: flex; }
.mle-headgroup { position: relative; border-radius: 4px; outline: 1px dashed transparent; outline-offset: 6px; }
.mle-edit .mle-headgroup:hover { outline-color: #a1a1aa; }
.mle-edit .mle-headgroup.mle-selected { outline: 2px solid #3b82f6; }
.mle-edit .mle-headgroup:hover > .mle-bar { display: flex; }

.mle-shell { container-type: inline-size; }
.mle-work { display: grid; grid-template-columns: 150px minmax(0, 1fr) 250px; gap: 12px; align-items: start; }
.mle-work.mle-alone { grid-template-columns: minmax(0, 1fr); }
/* Below Desk's sticky page head and form tabs. */
.mle-side { position: sticky; top: calc(var(--navbar-height, 48px) + 56px);
	max-height: calc(100vh - var(--navbar-height, 48px) - 72px); overflow-y: auto;
	background: var(--card-bg); border: 1px solid var(--border-color); border-radius: var(--border-radius-lg); padding: 10px; }
.mle-side-title { font-weight: 600; font-size: var(--text-sm); color: var(--heading-color, var(--text-color)); margin: 0 0 8px; }
.mle-palette { display: flex; flex-direction: column; gap: 6px; }
.mle-tile { display: flex; align-items: center; gap: 8px; width: 100%; padding: 6px 8px; text-align: left;
	border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--bg-color);
	color: var(--text-color); font-size: var(--text-sm); cursor: grab; }
.mle-tile:hover { border-color: var(--gray-500, #a1a1aa); }
.mle-tile-icon { width: 20px; text-align: center; color: var(--text-muted); font-weight: 600; }
.mle-tile-group { border-style: dashed; }
.mle-tile-count { margin-left: auto; font-size: var(--text-xs); color: var(--text-muted); background: var(--subtle-fg); border-radius: 8px; padding: 0 6px; }
.mle-list .mle-tile { margin: 8px 0; justify-content: center; border-style: dashed; }
.mle-prop { margin-bottom: 10px; }
.mle-gap { margin-top: 8px; }
.mle-prop > label { display: block; font-size: var(--text-xs); color: var(--text-muted); margin-bottom: 3px; }
.mle-prop textarea { resize: vertical; }
.mle-panel .mle-shot img { max-height: 130px; object-fit: cover; }
.mle-panel .mle-shot-empty { height: 70px; font-size: 12px; }
.mle-actions { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--border-color); }
.mle-swatch { display: inline-block; width: 16px; height: 16px; border-radius: 4px; vertical-align: middle; margin-right: 4px; border: 1px solid var(--border-color); }
@container (max-width: 860px) {
	.mle-work { grid-template-columns: minmax(0, 1fr); }
	.mle-side { position: static; max-height: none; }
	.mle-palette { flex-direction: row; flex-wrap: wrap; }
	.mle-palette .mle-tile { width: auto; }
}
`;

function addStyles() {
	if (document.getElementById("mit-letter-editor-css")) return;
	const style = document.createElement("style");
	style.id = "mit-letter-editor-css";
	style.textContent = CSS;
	document.head.appendChild(style);
}

// --- Inline controls --------------------------------------------------------------------------------------

// Make a box as tall as the text in it, so that a long line wraps the way it prints.
const grow = (el) => {
	if (!el) return;
	el.style.height = "auto";
	el.style.height = `${el.scrollHeight}px`;
};

// One line of text that wraps and grows like the text it stands for. Enter does not add a line.
const Line = {
	props: ["modelValue", "placeholder", "readonly", "cls"],
	emits: ["update:modelValue"],
	setup(props, { emit }) {
		const el = ref(null);
		const fit = () => grow(el.value);
		onMounted(fit);
		onUpdated(fit);
		return () =>
			h("textarea", {
				ref: el,
				rows: 1,
				class: `mle-in ${props.cls || ""}`,
				value: props.modelValue,
				placeholder: props.placeholder,
				readonly: props.readonly,
				onKeydown: (e) => e.key === "Enter" && e.preventDefault(),
				onInput: (e) => {
					emit("update:modelValue", e.target.value.replace(/\n/g, " "));
					fit();
				},
			});
	},
};

const line = (value, onInput, placeholder, readonly, cls = "") =>
	h(Line, { modelValue: value, placeholder, readonly, cls, "onUpdate:modelValue": onInput });

// A bulleted list, one box an item: Enter starts the next item, Backspace on an empty item removes it.
const Items = {
	props: ["modelValue", "placeholder", "readonly", "color"],
	emits: ["update:modelValue"],
	setup(props, { emit }) {
		const inputs = [];
		const focus = (i) => nextTick(() => inputs[i]?.focus());
		return () => {
			const lines = (props.modelValue || "").split("\n");
			const save = () => emit("update:modelValue", lines.join("\n"));
			const keydown = (e, i) => {
				if (e.key === "Enter") {
					e.preventDefault();
					lines.splice(i + 1, 0, "");
					save();
					focus(i + 1);
				} else if (e.key === "Backspace" && !e.target.value && lines.length > 1) {
					e.preventDefault();
					lines.splice(i, 1);
					save();
					focus(Math.max(i - 1, 0));
				} else if (e.key === "ArrowUp" && i > 0) {
					focus(i - 1);
				} else if (e.key === "ArrowDown" && i < lines.length - 1) {
					focus(i + 1);
				}
			};
			return h("div", lines.map((text, i) =>
				h("div", { class: "mle-item" }, [
					h("span", { style: { color: props.color } }, "•"),
					h("textarea", {
						ref: (el) => (inputs[i] = el),
						rows: 1,
						class: "mle-in",
						value: text,
						placeholder: i === 0 ? props.placeholder : "",
						readonly: props.readonly,
						onVnodeMounted: (box) => grow(box.el),
						onVnodeUpdated: (box) => grow(box.el),
						onInput: (e) => {
							lines[i] = e.target.value;
							save();
						},
						onKeydown: (e) => !props.readonly && keydown(e, i),
					}),
				]),
			));
		};
	},
};

// The desk's own Text Editor control (Quill), so formatting and sanitizing match every other field. Its
// toolbar shows only while the block is being edited. It passes the text on when the writer pauses, and at
// once when the editor asks for what still waits ("typed"), such as before a save.
const RichText = {
	props: ["modelValue", "readonly"],
	emits: ["update:modelValue"],
	setup(props, { emit }) {
		const el = ref(null);
		const typed = inject("typed");
		let known; // the text as the control writes it, so that drawing a letter does not change it
		let send;
		onMounted(() => {
			const control = frappe.ui.form.make_control({
				parent: el.value,
				df: { fieldtype: "Text Editor", fieldname: "mle_content", label: "", read_only: props.readonly ? 1 : 0 },
				render_input: true,
			});
			control.set_value(props.modelValue || "").then(() => (known = control.get_value() || ""));
			send = () => {
				const text = control.get_value() || "";
				if (known === undefined || text === known) return;
				known = text;
				emit("update:modelValue", text);
			};
			control.quill?.on("text-change", frappe.utils.debounce(send, 300));
			typed.add(send);
		});
		onBeforeUnmount(() => typed.delete(send));
		return () => h("div", { ref: el, class: "mle-rich" });
	},
};

// A field of the form, drawn with the desk's own control so it searches, validates and links as on the
// form. The form's copy is hidden while the editor is shown (see moveFields), so this is the only one.
const FormField = {
	props: ["frm", "fieldname", "readonly"],
	setup(props) {
		const el = ref(null);
		onMounted(() => {
			const { frm, fieldname } = props;
			const formControl = frm.fields_dict[fieldname];
			const control = frappe.ui.form.make_control({
				parent: el.value,
				// The control sets the form's value itself. The form redraws only its own copy, so draw this one too.
				df: { ...formControl.df, hidden: 0, read_only: props.readonly || formControl.df.read_only ? 1 : 0,
					onchange: () => control.set_formatted_input(frm.doc[fieldname]) },
				doctype: frm.doctype,
				docname: frm.doc.name,
				doc: frm.doc,
				frm,
				render_input: true,
			});
			if (formControl.get_query) control.get_query = formControl.get_query;
			control.set_value(frm.doc[fieldname] || "");
		});
		return () => h("div", { ref: el, class: "mle-formfield" });
	},
};

// Lines of "first | second", the way By the Numbers (a grid of figures) and Schedule (rows of date and place)
// keep them. Enter after the second box starts a new line; Backspace in an empty line removes it.
const Pairs = {
	props: ["modelValue", "readonly", "grid", "color", "first", "second"],
	emits: ["update:modelValue"],
	setup(props, { emit }) {
		const inputs = [];
		const focus = (i) => nextTick(() => inputs[i]?.focus());
		return () => {
			// Only the space that save() puts on each side of the bar comes off, so that a writer can type one.
			const rows = (props.modelValue || "").split("\n").map((line) => {
				const [first, ...rest] = line.split("|");
				return rest.length ? [first.replace(/ $/, ""), rest.join("|").replace(/^ /, "")] : [first, ""];
			});
			const save = () => emit("update:modelValue", rows.map(([a, b]) => (b ? `${a} | ${b}` : a)).join("\n"));
			const addRow = (at) => {
				rows.splice(at, 0, ["", ""]);
				save();
				focus(at * 2);
			};
			const keydown = (e, i, side) => {
				if (props.readonly) return;
				if (e.key === "Enter") {
					e.preventDefault();
					if (side === 0) focus(i * 2 + 1);
					else addRow(i + 1);
				} else if (e.key === "Backspace" && !rows[i][0] && !rows[i][1] && rows.length > 1) {
					e.preventDefault();
					rows.splice(i, 1);
					save();
					focus(Math.max(i - 1, 0) * 2);
				}
			};
			const box = (i, side, cls, placeholder) =>
				h("input", {
					ref: (el) => (inputs[i * 2 + side] = el),
					class: `mle-in ${cls}`,
					value: rows[i][side],
					placeholder,
					readonly: props.readonly,
					onInput: (e) => {
						rows[i][side] = e.target.value.replace(/\|/g, "/");
						save();
					},
					onKeydown: (e) => keydown(e, i, side),
				});
			const more = props.readonly
				? null
				: h("button", { type: "button", class: "mle-pair-add", onClick: () => addRow(rows.length) }, __("+ Add"));
			if (props.grid) {
				return h("div", { class: "mle-stats" }, [
					...rows.map((_, i) =>
						h("div", { class: "mle-stat" }, [
							h("div", { class: "mle-stat-num", style: { color: props.color } }, box(i, 0, "", props.first)),
							h("div", { class: "mle-stat-label" }, box(i, 1, "", props.second)),
						]),
					),
					more,
				]);
			}
			return h("div", { class: "mle-sched" }, [
				...rows.map((_, i) =>
					h("div", { class: "mle-sched-row" }, [
						h("div", { class: "mle-sched-when" }, box(i, 0, "", props.first)),
						h("div", { class: "mle-sched-where" }, box(i, 1, "", props.second)),
					]),
				),
				more,
			]);
		};
	},
};

// The writer's own HTML, drawn in a sandbox with no scripts. The server cleans it before it is sent or shown.
const HtmlFrame = {
	props: ["html"],
	setup(props) {
		const el = ref(null);
		const fit = () => {
			const doc = el.value?.contentDocument;
			if (doc?.documentElement) el.value.style.height = `${doc.documentElement.scrollHeight}px`;
		};
		return () =>
			h("iframe", {
				ref: el,
				class: "mle-htmlframe",
				sandbox: "allow-same-origin",
				srcdoc: `<!DOCTYPE html><html><body style="margin:0;font-family:${SERIF};font-size:17px;line-height:1.6;color:#27272a">${props.html || ""}</body></html>`,
				onLoad: fit,
			});
	},
};

// A photo as the letter shows it. Click the empty frame to upload; hover a photo to replace or remove it.
const Photo = {
	props: ["modelValue", "readonly", "frm", "empty"],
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
		return () => {
			if (!props.modelValue) {
				return props.readonly
					? null
					: h("div", { class: "mle-shot-empty", role: "button", onClick: pick }, props.empty || __("Click to add a photo"));
			}
			return h("div", { class: "mle-shot" }, [
				h("img", { src: props.modelValue, alt: "" }),
				props.readonly
					? null
					: h("div", { class: "mle-shot-tools" }, [
							h("button", { type: "button", onClick: pick }, __("Replace photo")),
							h("button", { type: "button", onClick: () => emit("update:modelValue", "") }, __("Remove")),
						]),
			]);
		};
	},
};

// --- Layout: each block as a card of plain fields ----------------------------------------------------------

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

// The same block as plain fields, for Layout.
function cardBody(block, ctx) {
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
		case "Three Photos":
			return [
				h("div", { class: "mle-grid3" }, ["image", "image_2", "image_3"].map((field) =>
					h(ImagePick, { modelValue: block[field], readonly, frm, "onUpdate:modelValue": set(field) }))),
				h("div", { class: "mle-gap" }, input(block.caption, set("caption"), __("Caption (optional)"), readonly)),
			];
		case "Photo & Text":
			return [
				h("div", { class: "mle-grid2" }, [
					h("div", [
						h(ImagePick, { modelValue: block.image, readonly, frm, "onUpdate:modelValue": set("image") }),
						h("div", { class: "mle-gap" }, h("select", { class: "form-control", disabled: readonly, value: block.align || "Left",
							onChange: (e) => set("align")(e.target.value) }, [
							h("option", { value: "Left" }, __("Photo on the left")),
							h("option", { value: "Right" }, __("Photo on the right")),
						])),
					]),
					h("div", [input(block.heading, set("heading"), __("Heading (optional)"), readonly), h("div", { class: "mle-gap" }, rich())]),
				]),
				h("div", { class: "mle-gap" }, input(block.caption, set("caption"), __("Caption (optional)"), readonly)),
			];
		case "Scripture":
			return [rich(), h("div", { class: "mle-gap" }, input(block.caption, set("caption"), __("Reference, e.g. John 3:16"), readonly))];
		case "Callout":
			return [input(block.heading, set("heading"), __("Callout heading"), readonly), h("div", { class: "mle-gap" }, rich())];
		case "By the Numbers":
			return [
				input(block.heading, set("heading"), __("This year, by God's grace"), readonly),
				h("div", { class: "mle-gap" }, textarea(block.items, set("items"), __("One a line: number | label, e.g. 120 | Bibles given"), readonly)),
			];
		case "Schedule":
			return [
				input(block.heading, set("heading"), __("Where we will be"), readonly),
				h("div", { class: "mle-gap" }, textarea(block.items, set("items"), __("One a line: date | place, e.g. Jan 12 | First Baptist, Dallas"), readonly)),
			];
		case "Goal":
			return [
				input(block.heading, set("heading"), __("What we are raising for"), readonly),
				h("div", { class: "mle-grid2 mle-gap" }, [
					input(block.percent, set("percent"), __("Percent reached, 0 to 100"), readonly, { type: "number", min: 0, max: 100 }),
					input(block.caption, set("caption"), __("e.g. $3,200 of $5,000"), readonly),
				]),
				h("div", { class: "mle-grid2 mle-gap" }, [
					input(block.button_label, set("button_label"), __("Button text (optional)"), readonly),
					input(block.button_url, set("button_url"), __("Button link (optional)"), readonly, { type: "url" }),
				]),
			];
		case "Video":
			return [
				h("div", { class: "mle-grid2" }, [
					input(block.button_url, set("button_url"), __("Video link, e.g. a YouTube address"), readonly, { type: "url" }),
					input(block.button_label, set("button_label"), __("Watch the video"), readonly),
				]),
				h("div", { class: "mle-gap" }, h(ImagePick, { modelValue: block.image || videoThumbnail(block.button_url), readonly, frm,
					"onUpdate:modelValue": set("image") })),
				h("div", { class: "mle-gap" }, input(block.caption, set("caption"), __("Caption (optional)"), readonly)),
			];
		case "Sign-off":
			return [
				h("div", { class: "mle-grid2" }, [
					h(ImagePick, { modelValue: block.image, readonly, frm, "onUpdate:modelValue": set("image") }),
					h("div", [rich(), h("div", { class: "mle-gap" }, input(block.heading, set("heading"), __("Your names"), readonly))]),
				]),
			];
		case "Spacer":
			return [h("div", { class: "mle-muted" }, __("Extra space between sections."))];
		case "HTML":
			return [
				h("textarea", { class: "form-control mle-code", rows: 8, value: block.html, disabled: readonly, spellcheck: false,
					placeholder: "<p>…</p>", onInput: (e) => set("html")(e.target.value) }),
				h("div", { class: "mle-muted mle-gap" }, __("Scripts and event handlers are removed before the letter is sent or shown.")),
			];
		case "Divider":
			return [h("div", { class: "mle-muted" }, __("A thin line between sections."))];
		default:
			return [];
	}
}


// --- Blocks -----------------------------------------------------------------------------------------------

// One block, drawn the way blocks.html draws it, with its words editable in place.
function blockView(block, { readonly, frm, look, selected }) {
	const set = (field) => (value) => (block[field] = value);
	const rich = () =>
		h(RichText, { key: `rich-${block._key}`, modelValue: block.content, readonly, "onUpdate:modelValue": set("content") });
	const photo = (field) => h(Photo, { modelValue: block[field], readonly, frm, "onUpdate:modelValue": set(field) });
	const caption = (placeholder) =>
		readonly && !block.caption ? null : h("div", { class: "mle-cap" }, line(block.caption, set("caption"), placeholder, readonly));
	switch (block.block_type) {
		case "Heading":
			return h("div", { class: "mle-h2", style: { color: look.primary } },
				line(block.heading, set("heading"), __("Section heading"), readonly));
		case "Text":
			return h("div", { class: "mle-text" }, rich());
		case "Quote":
			return h("div", { class: "mle-quote", style: { borderColor: look.primary } },
				[rich(), caption(__("Reference, e.g. Philippians 4:6"))]);
		case "Image":
			return h("div", { class: "mle-photo" }, [photo("image"), caption(__("Caption (optional)"))]);
		case "Two Images":
			return h("div", { class: "mle-photo" }, [
				h("div", { class: "mle-pair" }, [photo("image"), photo("image_2")]),
				caption(__("Caption (optional)")),
			]);
		case "Prayer Requests":
		case "Praises": {
			const praise = block.block_type === "Praises";
			const color = praise ? look.accent : look.primary;
			return h("div", { class: "mle-listbox", style: { borderColor: color, background: praise ? "#f0fdf4" : "#eff6ff" } }, [
				h("div", { class: "mle-listhead", style: { color } },
					line(block.heading, set("heading"), praise ? __("Praise God for") : __("Please pray for"), readonly)),
				h(Items, { modelValue: block.items, color, readonly, placeholder: __("Type an item, then Enter for the next"),
					"onUpdate:modelValue": set("items") }),
			]);
		}
		case "Button":
			return h("div", { class: "mle-btnbox" }, [
				h("div", { class: "mle-btn", style: { background: look.primary } },
					h("input", { class: "mle-in", value: block.button_label, placeholder: __("Button text"), readonly,
						size: Math.max((block.button_label || "").length, 11),
						onInput: (e) => set("button_label")(e.target.value) })),
				h("div", { class: "mle-url" },
					h("input", { class: "mle-in", type: "url", value: block.button_url, readonly,
						placeholder: __("Link, e.g. https://example.org/give"),
						onInput: (e) => set("button_url")(e.target.value) })),
			]);
		case "Three Photos":
			return h("div", { class: "mle-photo" }, [
				h("div", { class: "mle-trio" }, [photo("image"), photo("image_2"), photo("image_3")]),
				caption(__("Caption (optional)")),
			]);
		case "Photo & Text":
			return h("div", { class: `mle-pt ${block.align === "Right" ? "mle-pt-right" : ""}` }, [
				h("div", { class: "mle-pt-photo" }, [photo("image"), caption(__("Caption (optional)"))]),
				h("div", { class: "mle-pt-text" }, [
					readonly && !block.heading
						? null
						: h("div", { class: "mle-h3", style: { color: look.primary } },
								line(block.heading, set("heading"), __("Heading (optional)"), readonly)),
					rich(),
				]),
			]);
		case "Scripture":
			return h("div", { class: "mle-scripture", style: { borderColor: look.primary } }, [
				rich(),
				h("div", { class: "mle-scr-ref", style: { color: look.primary } },
					line(block.caption, set("caption"), __("Reference, e.g. John 3:16"), readonly)),
			]);
		case "Callout":
			return h("div", { class: "mle-callout" }, [
				h("div", { class: "mle-callout-head" }, line(block.heading, set("heading"), __("Callout heading"), readonly)),
				rich(),
			]);
		case "By the Numbers":
			return h("div", [
				h("div", { class: "mle-stats-head" }, line(block.heading, set("heading"), __("This year, by God's grace"), readonly)),
				h(Pairs, { modelValue: block.items, readonly, grid: true, color: look.primary,
					first: "120", second: __("Bibles given"), "onUpdate:modelValue": set("items") }),
			]);
		case "Schedule":
			return h("div", [
				h("div", { class: "mle-sched-head", style: { color: look.primary } },
					line(block.heading, set("heading"), __("Where we will be"), readonly)),
				h(Pairs, { modelValue: block.items, readonly, first: __("Date"), second: __("Church or place"),
					"onUpdate:modelValue": set("items") }),
			]);
		case "Goal": {
			const percent = Math.max(0, Math.min(100, Math.round(Number(block.percent) || 0)));
			return h("div", { class: "mle-goal" }, [
				h("div", { class: "mle-goal-head" }, line(block.heading, set("heading"), __("What we are raising for"), readonly)),
				h("div", { class: "mle-goal-bar" }, h("div", { style: { width: `${percent}%`, background: look.accent } })),
				h("div", { class: "mle-goal-line" }, [
					h("input", { class: "mle-in mle-pct", type: "number", min: 0, max: 100, value: block.percent, readonly,
						style: { color: look.accent }, onInput: (e) => set("percent")(e.target.value) }),
					h("b", { style: { color: look.accent } }, "%"),
					line(block.caption, set("caption"), __("e.g. $3,200 of $5,000"), readonly),
				]),
				block.button_url
					? h("div", { class: "mle-paperlink" }, h("span", { class: "mle-btn", style: { background: look.primary } },
							h("input", { class: "mle-in", value: block.button_label, readonly, placeholder: __("Help reach the goal"),
								size: Math.max((block.button_label || "").length, 18),
								onInput: (e) => set("button_label")(e.target.value) })))
					: null,
			]);
		}
		case "Video": {
			const thumbnail = block.image || videoThumbnail(block.button_url);
			return h("div", { class: "mle-video" }, [
				block.image || !thumbnail
					? photo("image")
					: h("div", { class: "mle-video-thumb" }, [h("img", { src: thumbnail, alt: "" }),
							h("div", { class: "mle-play" }, h("span", "▶"))]),
				h("div", { class: "mle-paperlink" }, h("span", { class: "mle-btn", style: { background: look.primary } },
					h("input", { class: "mle-in", value: block.button_label, readonly, placeholder: __("Watch the video"),
						size: Math.max((block.button_label || "").length, 15),
						onInput: (e) => set("button_label")(e.target.value) }))),
				h("div", { class: "mle-url" },
					h("input", { class: "mle-in", type: "url", value: block.button_url, readonly,
						placeholder: __("Video link, e.g. a YouTube address"),
						onInput: (e) => set("button_url")(e.target.value) })),
				caption(__("Caption (optional)")),
			]);
		}
		case "Sign-off":
			return h("div", { class: "mle-signoff" }, [
				h("div", { class: "mle-avatar" },
					h(Photo, { modelValue: block.image, readonly, frm, empty: __("Photo"), "onUpdate:modelValue": set("image") })),
				h("div", { class: "mle-signoff-text" }, [
					rich(),
					h("div", { class: "mle-signoff-name", style: { color: look.primary } },
						line(block.heading, set("heading"), __("Your names"), readonly)),
				]),
			]);
		case "Spacer":
			return h("div", { class: "mle-spacer" });
		case "HTML":
			return h("div", [
				block.html
					? h(HtmlFrame, { html: block.html })
					: h("div", { class: "mle-html-empty" }, readonly ? "" : __("Click here, then write your HTML below.")),
				selected && !readonly
					? h("textarea", { class: "mle-code", value: block.html, spellcheck: false, placeholder: "<p>…</p>",
							onInput: (e) => set("html")(e.target.value) })
					: null,
			]);
		case "Divider":
			return h("div", { class: "mle-divider" }, h("div"));
		default:
			return null;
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
		// A reader who cannot change the letter starts on the preview.
		// Layout (plain fields), Edit (on the letter) or Preview; a writer's last choice is kept.
		const VIEW = "mit_letter_editor_view";
		const saved = localStorage.getItem(VIEW);
		const view = ref(readonly ? "preview" : ["layout", "edit", "preview"].includes(saved) ? saved : "edit");
		watch(view, (shown) => !readonly && localStorage.setItem(VIEW, shown));
		const mode = ref(config.outputs[0] || "email");
		const html = ref("");
		const loading = ref(false);

		// The page draws fields of the form too (title, cover, date) and the missionary's look. frm.doc is not
		// reactive, so letter_editor.js calls touch() when one of them changes.
		const tick = ref(0);
		const look = reactive({ primary: "#2b6cb0", accent: "#2f855a" });
		let lookFor = null;
		const loadLook = () => {
			const missionary = frm.doc.missionary || "";
			if (missionary === lookFor) return;
			lookFor = missionary;
			frappe.xcall(`${API}.get_look`, { doctype: frm.doctype, missionary }, "GET").then((result) => {
				if (lookFor === missionary) Object.assign(look, result);
			});
		};
		loadLook();
		props.api.touch = () => {
			tick.value++;
			loadLook();
		};

		// The letter that this editor shows, also when its first save has renamed it or the form has moved on.
		const name = frm.doc.name;
		const letter = () => frappe.get_doc(frm.doctype, frappe.model.new_names[name] || name);
		const typed = new Set();
		provide("typed", typed);
		let written = JSON.stringify(state.blocks);
		const writeBack = () => {
			typed.forEach((send) => send());
			const blocks = JSON.stringify(state.blocks);
			const doc = letter();
			if (readonly || !doc || blocks === written) return;
			written = blocks;
			frappe.model.clear_table(doc, field);
			state.blocks.forEach((block) =>
				Object.assign(frappe.model.add_child(doc, frm.fields_dict[field].df.options, field),
					Object.fromEntries(FIELDS.map((f) => [f, block[f] || ""]))),
			);
			if (doc === frm.doc) frm.dirty();
			else doc.__unsaved = 1;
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

		const later = frappe.utils.debounce(writeBack, 400);
		watch(() => JSON.stringify(state.blocks), later);
		watch(mode, refreshPreview);
		// Another view draws the blocks again. The preview is drawn by the server, so ask for it only when it is shown.
		watch(view, (shown) => {
			writeBack();
			if (shown === "preview") refreshPreview();
		});
		onBeforeUnmount(writeBack);
		onMounted(() => view.value === "preview" && refreshPreview());

		props.api.flush = writeBack;

		// The block whose properties show on the right; none shows the letter's own.
		const selected = ref(null);
		// The selected key of the letter's heading group, which shows the letter's own settings.
		const HEAD = "__head__";

		// The page's print shape: a letter grows as it needs; a smaller page (a bulletin insert, a card) has a
		// fixed size in design pixels, the same size the server lays it out at.
		const pageKey = () => {
			const key = config.page_field && String(frm.doc[config.page_field] || "").toLowerCase();
			return key && config.pages?.[key] ? key : config.page || "letter";
		};
		const pageSize = () => (pageKey() === "letter" ? null : config.pages?.[pageKey()] || null);
		const parts = config.parts || ["head", "signature", "give", "footer"];
		const hasBack = () => !config.sides_field || frm.doc[config.sides_field] !== "Front only";
		const current = () => state.blocks.find((block) => block._key === selected.value) || null;
		const blockEls = {};
		const select = (block) => (selected.value = block ? block._key : null);
		// Show a new block, and put the cursor in its first box.
		const reveal = (block) =>
			nextTick(() => {
				const el = blockEls[block._key];
				if (!el) return;
				el.scrollIntoView({ block: "center", behavior: "smooth" });
				el.querySelector("textarea, input, .ql-editor")?.focus({ preventScroll: true });
			});
		const insert = (blocks, at) => {
			state.blocks.splice(at, 0, ...blocks);
			select(blocks[0]);
			reveal(blocks[0]);
		};
		// The blocks to add, from the Blocks tab of Letter Editor settings: standard types and saved blocks
		// that start with content. Until the list arrives, the standard types.
		const palette = ref(config.block_types.map((type) => ({ label: type, block_type: type, is_standard: 1, preset: {} })));
		frappe.xcall(`${API}.get_palette`, { doctype: frm.doctype }, "GET").then((list) => (palette.value = list));
		const tileLabel = (item) => (item.is_standard ? LABELS[item.block_type] || item.block_type : item.label);
		const tileIcon = (item) => (item.is_group ? "▤" : ICONS[item.block_type] || "+");
		// The new blocks a tile adds: one, or each block of a group, as copies the writer can change.
		const fromPalette = (item) =>
			(item.is_group ? item.blocks : [item]).map((one) => ({ ...blank(one.block_type), ...one.preset }));
		// From the palette: after the selected block, or at the end.
		const add = (item) => {
			const i = state.blocks.findIndex((block) => block._key === selected.value);
			insert(fromPalette(item), i < 0 ? state.blocks.length : i + 1);
		};
		const duplicate = (i) => insert([{ ...state.blocks[i], _key: ++keySeq }], i + 1);
		const move = (i, dir) => {
			const j = i + dir;
			if (j < 0 || j >= state.blocks.length) return;
			const [block] = state.blocks.splice(i, 1);
			state.blocks.splice(j, 0, block);
		};
		const remove = (i) => {
			if (state.blocks[i]._key === selected.value) selected.value = null;
			state.blocks.splice(i, 1);
		};

		// Drag a block by its handle. Sortable moves the DOM node itself, so put it back and let Vue
		// redraw the list from the new order. Desk loads SortableJS as window.Sortable.
		let sortable = null;
		const sortableList = (el) => {
			if (sortable && sortable.el !== el) {
				sortable.destroy();
				sortable = null;
			}
			if (!el || sortable || readonly || !window.Sortable) return;
			sortable = window.Sortable.create(el, {
				group: { name: "mle-blocks", pull: false, put: ["mle-palette"] },
				handle: ".mle-grip",
				animation: 150,
				ghostClass: "mle-ghost",
				onEnd: ({ item, from, to, oldIndex, newIndex }) => {
					if (from !== to || oldIndex === newIndex) return;
					from.removeChild(item);
					from.insertBefore(item, from.children[oldIndex] || null);
					move(oldIndex, newIndex - oldIndex);
				},
				// A tile dropped from the palette: give the tile back to the palette, add the block here.
				onAdd: ({ item, clone, newIndex }) => {
					clone.parentNode.replaceChild(item, clone);
					const picked = palette.value[cint(item.dataset.index)];
					if (picked) insert(fromPalette(picked), newIndex);
				},
			});
		};
		let paletteSortable = null;
		const paletteList = (el) => {
			if (paletteSortable && paletteSortable.el !== el) {
				paletteSortable.destroy();
				paletteSortable = null;
			}
			if (!el || paletteSortable || readonly || !window.Sortable) return;
			paletteSortable = window.Sortable.create(el, {
				group: { name: "mle-palette", pull: "clone", put: false },
				sort: false,
				animation: 150,
			});
		};
		onBeforeUnmount(() => {
			sortable?.destroy();
			paletteSortable?.destroy();
		});

		// Nothing sits above the editor on a saved letter. A required Missionary (or the doctype's other editor_fields,
		// such as a Trip Update's trip), and a required title that the page does not draw (a card's name), are set in
		// the editor: at the top of Layout and in Edit's Letter panel. An optional one stays on the form, and so does
		// the title of a campaign, whose editor is gone when it sends a letter.
		const title = frm.meta.title_field;
		const staysOnForm = frm.meta.autoname === `field:${title}` || !!frm.fields_dict[config.blocks_field].df.depends_on;
		const editorFields = config.editor_fields || ["missionary"];
		const moved = [title !== config.title_field && !staysOnForm ? title : null, ...editorFields].filter(
			(name) => frm.fields_dict[name]?.df.reqd && !frm.fields_dict[name].df.read_only && !readonly);
		const moveFields = () => {
			moved.forEach((name) => frm.toggle_display(name, false));
			// A title the page draws is typed there, and the others are changed from the form's heading, so once saved
			// its row goes too. Desk does this itself only for a doctype named by its title.
			if (title && (title === config.title_field || staysOnForm) && !frm.is_new()) frm.toggle_display(title, false);
		};
		onMounted(moveFields);
		const movedFields = () =>
			moved.map((name) => h(FormField, { key: `${name}-${frm.doc.name}`, frm, fieldname: name, readonly }));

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

		// Hide Desk's two sidebars and use the full width (missionsit.letter_desk in letter_editor.js), and
		// keep the choice for the next letter. Narrow screens hide the sidebars already.
		const WIDE = "mit_letter_editor_hide_sidebar";
		const canHide = () => !frappe.utils.is_xs() && !frappe.utils.is_sm();
		const sidebarsHidden = ref(localStorage.getItem(WIDE) === "1");
		const applySidebars = () => canHide() && missionsit.letter_desk?.setWide(sidebarsHidden.value, frm);
		// The button is offered while writing; the choice holds in Preview too.
		const writing = () => view.value !== "preview";
		const toggleSidebars = () => {
			sidebarsHidden.value = !sidebarsHidden.value;
			localStorage.setItem(WIDE, sidebarsHidden.value ? "1" : "0");
			applySidebars();
		};
		onMounted(applySidebars);

		// --- Publish: the letter out of the editor, as a PDF, a web page and a QR code of that page ---
		const canWeb = config.outputs.includes("web") && !!frm.fields_dict.publish_on_web;
		const share = (then) => {
			if (frm.is_new()) return frappe.msgprint(__("Save the letter first."));
			frappe.xcall(`${API}.get_share`, { doctype: frm.doctype, name: frm.doc.name }, "GET").then(then);
		};
		// Readers see the page only beside the missionary's published profile; say so instead of a dead link.
		const notLiveYet = (info) =>
			!info.live &&
			frappe.msgprint({
				title: __("Published, but not visible yet"),
				indicator: "orange",
				message: __("Letters show on the web beside the missionary's public profile, and that profile is not published yet."),
			});
		const setPublished = (on) => {
			const save = () => {
				frm.set_value("publish_on_web", on ? 1 : 0);
				frm.save().then(() => {
					if (!on) return frappe.show_alert({ message: __("Taken off the web"), indicator: "orange" });
					share((info) => {
						frappe.show_alert({ message: __("Published online"), indicator: "green" });
						notLiveYet(info);
					});
				});
			};
			if (on) save();
			else frappe.confirm(__("Take this letter off the web? Its link and QR code stop working."), save);
		};
		const showQr = () =>
			share((info) => {
				const fileName = `${frappe.scrub(frm.doc[config.title_field] || frm.doc.name)}-qr.png`;
				const dialog = new frappe.ui.Dialog({
					title: __("QR Code"),
					fields: [{ fieldname: "code", fieldtype: "HTML" }],
					primary_action_label: __("Download"),
					primary_action: () => downloadQr(info.qr_svg, fileName),
					secondary_action_label: __("Copy link"),
					secondary_action: () => frappe.utils.copy_to_clipboard(info.url),
				});
				dialog.fields_dict.code.$wrapper.html(`
					<div style="text-align:center">
						<div class="mle-qr">${info.qr_svg}</div>
						<p class="mle-muted" style="word-break:break-all">${frappe.utils.escape_html(info.url)}</p>
						<p class="mle-muted">${__("Print it on a bulletin insert or a prayer card, so people can open the letter with a phone.")}</p>
					</div>`);
				dialog.show();
				notLiveYet(info);
			});
		// The letter's own link (its Web ID), to copy or pass on by email, WhatsApp or Facebook.
		const showShare = () =>
			share((info) => {
				const title = frm.doc[config.title_field] || frm.doc.name;
				const text = encodeURIComponent(`${title}: ${info.url}`);
				const places = [
					[__("Email"), `mailto:?subject=${encodeURIComponent(title)}&body=${text}`],
					["WhatsApp", `https://wa.me/?text=${text}`],
					["Facebook", `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(info.url)}`],
				];
				const dialog = new frappe.ui.Dialog({
					title: __("Share Link"),
					fields: [
						{ fieldname: "url", fieldtype: "Data", label: __("Link"), read_only: 1, default: info.url },
						{ fieldname: "places", fieldtype: "HTML" },
					],
					primary_action_label: __("Copy link"),
					primary_action: () => {
						frappe.utils.copy_to_clipboard(info.url);
						dialog.hide();
					},
				});
				const row = $(`<div class="mle-share"></div>`);
				places.forEach(([label, href]) =>
					$(`<a class="btn btn-sm btn-default" target="_blank" rel="noopener"></a>`).attr("href", href).text(label).appendTo(row),
				);
				if (navigator.share) {
					$(`<button class="btn btn-sm btn-default"></button>`).text(__("More…"))
						.on("click", () => navigator.share({ title, url: info.url }).catch(() => {}))
						.appendTo(row);
				}
				dialog.fields_dict.places.$wrapper.append(row);
				dialog.show();
				notLiveYet(info);
			});
		const menuItem = (label, onClick, disabled = false, title = "") =>
			h("li", h("a", { class: `dropdown-item ${disabled ? "disabled text-muted" : ""}`, href: "#", title,
				onClick: (e) => {
					e.preventDefault();
					if (!disabled) onClick();
				} }, label));
		// Print: the letter as it is now, saved or not, on paper from the browser. It is drawn in a hidden frame
		// where no script runs, and printed from here.
		const printLetter = () => {
			let frozen = true;
			const thaw = () => frozen && !(frozen = false) && frappe.dom.unfreeze();
			frappe.dom.freeze(__("Getting the letter ready to print…"));
			setTimeout(thaw, 15000); // never leave the desk frozen if the frame does not load
			frappe
				.call({ method: `${API}.preview`, args: { doctype: frm.doctype, doc: frm.doc, mode: "print" } })
				.then((r) => {
					const frame = document.createElement("iframe");
					frame.setAttribute("sandbox", "allow-same-origin allow-modals");
					frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden";
					frame.onload = () => {
						thaw();
						frame.contentWindow.focus();
						frame.contentWindow.print();
						setTimeout(() => frame.remove(), 60000);
					};
					frame.srcdoc = r.message || "";
					document.body.appendChild(frame);
				}, thaw);
		};
		const publishMenu = () => {
			const published = !!frm.doc.publish_on_web && !!frm.doc.web_id && !frm.is_new();
			const items = [
				config.outputs.includes("print") ? menuItem(__("Print"), printLetter) : null,
				config.outputs.includes("pdf") ? menuItem(__("Download PDF"), pdf) : null,
				canWeb ? menuItem(__("View online"), () => share((info) => window.open(info.url, "_blank")),
					!published, __("Publish the letter online first")) : null,
				canWeb && !readonly
					? menuItem(published ? __("Unpublish online") : __("Publish online"), () => setPublished(!published))
					: null,
				canWeb ? menuItem(__("QR Code"), showQr, !published, __("Publish the letter online first")) : null,
				canWeb ? menuItem(__("Share Link"), showShare, !published, __("Publish the letter online first")) : null,
			].filter(Boolean);
			if (!items.length) return null;
			return h("div", { class: "btn-group" }, [
				h("button", { type: "button", class: "btn btn-xs btn-primary dropdown-toggle", "data-toggle": "dropdown",
					"aria-haspopup": "true", "aria-expanded": "false" }, [__("Publish"), " ", h("span", { class: "caret" })]),
				h("ul", { class: "dropdown-menu dropdown-menu-right" }, items),
			]);
		};

		const switcher = () =>
			h("div", { class: "btn-group" }, [["layout", __("Layout")], ["edit", __("Edit")], ["preview", __("Preview")]].map(([key, label]) =>
				h("button", { type: "button", class: `btn btn-sm ${view.value === key ? "btn-primary" : "btn-default"}`,
					onClick: () => (view.value = key) }, label),
			));

		// Above the letter: Edit or Preview, and in the preview which output to show.
		// Above the letter, in three parts: Edit or Preview on the left; in the preview, which output to show in
		// the middle, always in the same order; Publish and the sidebars button on the right.
		const outputButtons = () =>
			h("div", { class: "btn-group" },
				OUTPUT_ORDER.filter((m) => config.outputs.includes(m)).map((m) =>
					h("button", { type: "button", class: `btn btn-xs ${mode.value === m ? "btn-primary" : "btn-default"}`,
						onClick: () => (mode.value = m) }, OUTPUTS[m]),
				),
			);
		const topBar = () =>
			h("div", { class: "mle-top" }, [
				h("div", { class: "mle-top-left" }, switcher()),
				h("div", { class: "mle-top-middle" }, view.value === "preview" ? outputButtons() : null),
				h("div", { class: "mle-top-right" }, [
					view.value === "preview" && loading.value ? h("span", { class: "mle-muted" }, __("Updating…")) : null,
					view.value === "preview" ? publishMenu() : null,
					canHide() && writing()
						? h("button", { type: "button", class: "btn btn-sm btn-default", onClick: toggleSidebars,
								title: __("Hide or show the sidebars on both sides, to give the letter more room") },
								sidebarsHidden.value ? __("Show sidebars") : __("Hide sidebars"))
						: null,
				]),
			]);

		// The hover bar of one block: drag handle, its kind, move and remove.
		const blockBar = (block, i) =>
			h("div", { class: "mle-bar" }, [
				h("span", { class: "mle-grip", title: __("Drag to move") }, "⠿"),
				h("span", { class: "mle-kind" }, LABELS[block.block_type] || block.block_type),
				h("button", { type: "button", disabled: i === 0, title: __("Move up"), onClick: () => move(i, -1) }, "↑"),
				h("button", { type: "button", disabled: i === state.blocks.length - 1, title: __("Move down"),
					onClick: () => move(i, 1) }, "↓"),
				h("button", { type: "button", class: "mle-del", title: __("Remove"), onClick: () => remove(i) }, "✕"),
			]);

		// What the letter shows above the blocks: masthead, cover photo, title and date.
		const pageHead = () => {
			const doc = frm.doc;
			const date = config.date_field && doc[config.date_field];
			const issue = config.issue_field && doc[config.issue_field];
			const when = [issue ? __("Issue {0}", [issue]) : "", date ? moment(date).format("MMMM D, YYYY") : ""]
				.filter(Boolean).join(" \u00b7 ");
			const fixed = __("Set in Editor settings");
			return [
				look.logo || look.display_name
					? h("div", { class: "mle-masthead mle-fixed", title: fixed }, [
							look.logo ? h("img", { src: look.logo, alt: "" }) : null,
							look.display_name ? h("p", { class: "mle-org" }, look.display_name) : null,
						])
					: null,
				config.cover_field && (doc[config.cover_field] || !readonly)
					? h("div", { class: "mle-coverbox" },
							h(Photo, { modelValue: doc[config.cover_field], readonly, frm, empty: __("Click to add a cover photo"),
								"onUpdate:modelValue": (url) => frm.set_value(config.cover_field, url) }))
					: null,
				config.title_field
					? h("div", { class: "mle-titlebox" }, [
							line(doc[config.title_field], (value) => frm.set_value(config.title_field, value),
								__("Letter title"), readonly, "mle-title"),
							when ? h("p", { class: "mle-date" }, when) : null,
						])
					: null,
			];
		};

		// Where the text of a small page ends and its give link's QR code stands, the same as face.html prints it.
		const corner = (size) => {
			const card = !!config.sides_field;
			const [width, height] = size;
			const [edge, code] = card ? [14, 66] : [28, 88];
			const give = parts.includes("give") ? look.give_url : "";
			const beside = !!give && width > height;
			return { card, edge, code, give, beside, end: height - edge - (give && !beside ? code + 10 : 0), height };
		};
		const cornerView = ({ card, edge, code, give, beside, end, height }) =>
			give
				? h("div", {
						class: `mle-corner mle-fixed ${beside ? "mle-corner-column" : ""}`,
						title: __("Set in Editor settings"),
						style: beside
							? { right: `${edge}px`, top: `${edge}px`, width: "84px", height: `${height - 2 * edge}px` }
							: { right: `${edge}px`, left: `${edge}px`, top: `${end + 10}px`, height: `${code}px` },
					}, [
						h("div", [
							h("b", { style: { color: look.primary } }, look.give_label),
							h("span", card ? give.replace(/^https?:\/\//, "") : give),
						]),
						h("img", { src: look.give_qr, alt: "", width: code, height: code }),
					])
				: null;

		// What the letter shows below the blocks, from the look: signature, give button and footer.
		const pageFoot = (size) => {
			const fixed = __("Set in Editor settings");
			return [
				look.signature && parts.includes("signature")
					? h("div", { class: "mle-sign mle-fixed", title: fixed, innerHTML: look.signature })
					: null,
				look.give_url && parts.includes("give") && !size
					? h("div", { class: "mle-give mle-fixed", title: fixed },
							h("span", { class: "mle-btn", style: { background: look.primary } }, look.give_label))
					: null,
				parts.includes("footer") ? h("div", { class: "mle-foot mle-fixed", title: fixed }, look.footer || "") : null,
			];
		};

		// Left: the blocks to add. Click one, or drag it onto the page.
		const paletteView = () =>
			h("div", { class: "mle-side" }, [
				h("div", { class: "mle-side-title" }, __("Add a block")),
				h("div", { class: "mle-palette", ref: paletteList }, palette.value.map((item, i) =>
					h("button", { type: "button", class: `mle-tile ${item.is_group ? "mle-tile-group" : ""}`, "data-index": i,
						key: `${i}-${item.label}`, onClick: () => add(item),
						title: item.is_group
							? __("Adds {0} blocks: {1}", [item.blocks.length,
								item.blocks.map((one) => LABELS[one.block_type] || one.block_type).join(", ")])
							: __("Click to add, or drag onto the letter") }, [
						h("span", { class: "mle-tile-icon" }, tileIcon(item)),
						tileLabel(item),
						item.is_group ? h("span", { class: "mle-tile-count" }, item.blocks.length) : null,
					]),
				)),
			]);

		const prop = (label, control) => h("div", { class: "mle-prop" }, [h("label", label), control]);
		const box = (value, onInput, placeholder = "", type = "text") =>
			h("input", { class: "form-control form-control-sm", type, value, placeholder,
				onInput: (e) => onInput(e.target.value) });
		const hint = (text) => h("p", { class: "mle-muted" }, text);
		const area = (value, onInput, placeholder = "", rows = 6, cls = "") =>
			h("textarea", { class: `form-control form-control-sm ${cls}`, rows, value, placeholder, spellcheck: !cls,
				onInput: (e) => onInput(e.target.value) });
		const choose = (value, onChange, options) =>
			h("select", { class: "form-control form-control-sm", value, onChange: (e) => onChange(e.target.value) },
				options.map(([key, label]) => h("option", { value: key }, label)));

		// Right, with a block selected: every setting of that block.
		const blockPanel = (block) => {
			const i = state.blocks.indexOf(block);
			const set = (field) => (value) => (block[field] = value);
			const photo = (field) =>
				h(Photo, { modelValue: block[field], readonly, frm, "onUpdate:modelValue": set(field) });
			const caption = () => prop(__("Caption"), box(block.caption, set("caption"), __("Optional")));
			const fields = {
				Heading: () => [prop(__("Heading"), box(block.heading, set("heading")))],
				Text: () => [hint(__("Type and format the text on the letter."))],
				Quote: () => [hint(__("Type the quote on the letter.")),
					prop(__("Reference"), box(block.caption, set("caption"), __("e.g. Philippians 4:6")))],
				Image: () => [prop(__("Photo"), photo("image")), caption()],
				"Two Images": () => [prop(__("Left photo"), photo("image")), prop(__("Right photo"), photo("image_2")), caption()],
				"Prayer Requests": () => listFields(),
				Praises: () => listFields(),
				Button: () => [prop(__("Button text"), box(block.button_label, set("button_label"))),
					prop(__("Link"), box(block.button_url, set("button_url"), "https://", "url"))],
				Divider: () => [hint(__("A thin line between sections."))],
				"Three Photos": () => [prop(__("Left photo"), photo("image")), prop(__("Middle photo"), photo("image_2")),
					prop(__("Right photo"), photo("image_3")), caption()],
				"Photo & Text": () => [
					prop(__("Photo"), photo("image")),
					prop(__("Photo side"), choose(block.align || "Left", set("align"),
						[["Left", __("Photo on the left")], ["Right", __("Photo on the right")]])),
					prop(__("Heading"), box(block.heading, set("heading"), __("Optional"))),
					caption(),
					hint(__("Type and format the text on the letter.")),
				],
				Scripture: () => [hint(__("Type the verse on the letter.")),
					prop(__("Reference"), box(block.caption, set("caption"), __("e.g. John 3:16")))],
				Callout: () => [prop(__("Heading"), box(block.heading, set("heading"))),
					hint(__("Type the text of the callout on the letter."))],
				"By the Numbers": () => [prop(__("Heading"), box(block.heading, set("heading"), __("Optional"))),
					prop(__("Numbers, one a line: number | label"), area(block.items, set("items"), "120 | Bibles given"))],
				Schedule: () => [prop(__("Heading"), box(block.heading, set("heading"), __("Optional"))),
					prop(__("Dates, one a line: date | place"), area(block.items, set("items"), "Jan 12 | First Baptist, Dallas"))],
				Goal: () => [
					prop(__("Heading"), box(block.heading, set("heading"))),
					prop(__("Percent reached"), box(block.percent, set("percent"), "0 to 100", "number")),
					prop(__("Caption"), box(block.caption, set("caption"), __("e.g. $3,200 of $5,000"))),
					prop(__("Button text"), box(block.button_label, set("button_label"), __("Optional"))),
					prop(__("Button link"), box(block.button_url, set("button_url"), __("Leave empty for no button"), "url")),
				],
				Video: () => [
					prop(__("Video link"), box(block.button_url, set("button_url"), "https://youtu.be/…", "url")),
					prop(__("Button text"), box(block.button_label, set("button_label"), __("Watch the video"))),
					prop(__("Thumbnail"), photo("image")),
					hint(__("A YouTube link gets its thumbnail by itself. Email cannot play video, so the letter links to it.")),
					caption(),
				],
				"Sign-off": () => [prop(__("Photo"), photo("image")), prop(__("Names"), box(block.heading, set("heading"))),
					hint(__("Type the closing words on the letter."))],
				Spacer: () => [hint(__("Extra space between sections."))],
				HTML: () => [
					prop(__("HTML"), area(block.html, set("html"), "<p>…</p>", 14, "mle-code")),
					hint(__("Scripts and event handlers are removed before the letter is sent or shown.")),
				],
			};
			const listFields = () => [
				prop(__("Heading"), box(block.heading, set("heading"),
					block.block_type === "Praises" ? __("Praise God for") : __("Please pray for"))),
				prop(__("Items, one a line"), h("textarea", { class: "form-control form-control-sm", rows: 6,
					value: block.items, onInput: (e) => set("items")(e.target.value) })),
			];
			const action = (label, onClick, disabled = false, cls = "btn-default") =>
				h("button", { type: "button", class: `btn btn-xs ${cls}`, disabled, onClick }, label);
			return [
				h("div", { class: "mle-side-title" }, LABELS[block.block_type] || block.block_type),
				...(fields[block.block_type] || (() => []))(),
				h("div", { class: "mle-actions" }, [
					action(__("Move up"), () => move(i, -1), i === 0),
					action(__("Move down"), () => move(i, 1), i === state.blocks.length - 1),
					action(__("Duplicate"), () => duplicate(i)),
					action(__("Remove"), () => remove(i), false, "btn-danger"),
				]),
			];
		};

		// Right, with nothing selected: the letter's own fields and look.
		const label = (fieldname, fallback) => __(frm.fields_dict[fieldname]?.df.label || fallback);
		const letterPanel = () => {
			const doc = frm.doc;
			return [
				h("div", { class: "mle-side-title" }, __(frm.doctype)),
				...movedFields(),
				...[config.page_field, config.sides_field].filter((name) => name && frm.fields_dict[name]).map((name) =>
					h(FormField, { key: `${name}-${frm.doc.name}`, frm, fieldname: name, readonly })),
				config.title_field
					? prop(label(config.title_field, __("Title")),
						box(doc[config.title_field], (value) => frm.set_value(config.title_field, value)))
					: null,
				config.cover_field
					? prop(label(config.cover_field, __("Cover photo")), h(Photo, { modelValue: doc[config.cover_field], readonly, frm,
							"onUpdate:modelValue": (url) => frm.set_value(config.cover_field, url) }))
					: null,
				config.merge_fields.length
					? prop(__("Filled in for each recipient (click to copy)"), h("div", config.merge_fields.map((name) =>
							h("span", { class: "mle-chip", title: __("Copy"),
								onClick: () => frappe.utils.copy_to_clipboard(`{${name}}`) }, `{${name}}`))))
					: null,
				prop(__("Look"), h("div", [
					h("div", { class: "mle-muted" }, [
						h("span", { class: "mle-swatch", style: { background: look.primary } }),
						h("span", { class: "mle-swatch", style: { background: look.accent } }),
						look.display_name || "",
					]),
					frappe.model.can_read("Mit Configs Settings")
						? h("button", { type: "button", class: "btn btn-xs btn-default mle-gap",
								onClick: () => frappe.set_route("Form", "Mit Configs Settings") }, __("Change the look"))
						: null,
				])),
				hint(__("Click a block on the letter to change it here.")),
			];
		};

		const panelView = () => {
			const block = current();
			return h("div", { class: "mle-side mle-panel" }, block ? blockPanel(block) : letterPanel());
		};

		// Middle: the letter itself, typed on in place.
		const sized = (size) => (size ? { width: `${size[0]}px`, minHeight: `${size[1]}px` } : null);
		const headGroup = (label, children, extra = {}) =>
			h("div", {
				...extra,
				class: `mle-headgroup ${extra.class || ""} ${selected.value === HEAD ? "mle-selected" : ""}`,
				onFocusin: () => (selected.value = HEAD),
				onMousedown: () => (selected.value = HEAD),
			}, [readonly ? null : h("div", { class: "mle-bar" }, h("span", { class: "mle-kind" }, label)), ...children]);

		// A card's front, drawn like card_front.html: the photo, the name and the tagline.
		const frontView = (size) => {
			const [width, height] = size;
			const wide = width > height;
			const doc = frm.doc;
			const words = wide && doc[config.cover_field] ? width * 0.52 : width;
			return headGroup(__("Card front"), [
				config.cover_field
					? h("div", { class: "mle-front-photo" }, h(Photo, { modelValue: doc[config.cover_field], readonly, frm,
							empty: __("Click to add a photo"),
							"onUpdate:modelValue": (url) => frm.set_value(config.cover_field, url) }))
					: null,
				h("div", { class: "mle-front-words",
					style: { fontSize: `${Math.min(18, Math.max(11, Math.floor(words / 15)))}px` } }, [
					look.logo ? h("img", { src: look.logo, alt: "" }) : null,
					h("p", { class: "mle-front-name", style: { color: look.primary,
						fontSize: `${Math.min(30, Math.max(16, Math.floor(words / 9)))}px` } }, look.display_name || ""),
					h("div", { class: "mle-front-rule", style: { background: look.accent } }),
					config.title_field
						? line(doc[config.title_field], (value) => frm.set_value(config.title_field, value),
							__("Tagline"), readonly, "mle-front-tag")
						: null,
				]),
			], {
				class: `mle-page mle-sized mle-front ${wide ? "mle-front-wide" : ""} ${readonly ? "" : "mle-edit"}`,
				style: { width: `${width}px`, height: `${height}px` },
			});
		};

		const pageView = () => {
			const size = pageSize();
			const card = !!config.sides_field && size;
			const place = size && corner(size);
			return h("div", { class: "mle-canvas" }, [
				card ? h("div", { class: "mle-side-label" }, __("Front")) : null,
				card ? frontView(size) : null,
				card && hasBack() ? h("div", { class: "mle-side-label" }, __("Back")) : null,
				card && !hasBack() ? null : h("div", {
					class: `mle-page ${size ? "mle-sized" : ""} ${card ? "mle-cardback" : ""} ${
						place?.beside ? "mle-beside" : ""} ${readonly ? "" : "mle-edit"}`,
					style: sized(size),
					// A click on the page outside every block shows the letter's own settings.
					onMousedown: (e) => !e.target.closest(".mle-block, .mle-headgroup") && select(null),
				}, [
					// The heading is one group: a click on the masthead, cover photo, title or date shows its settings.
					parts.includes("head") ? headGroup(__("Letter heading"), pageHead()) : null,
					h("div", { class: "mle-body" }, [
						h("div", { class: "mle-list", ref: sortableList }, state.blocks.map((block, i) =>
							h("div", {
								class: `mle-block ${block._key === selected.value ? "mle-selected" : ""}`,
								key: block._key,
								ref: (el) => (el ? (blockEls[block._key] = el) : delete blockEls[block._key]),
								onFocusin: () => select(block),
								onMousedown: () => select(block),
							}, [
								readonly ? null : blockBar(block, i),
								blockView(block, { readonly, frm, look, selected: block._key === selected.value }),
							]),
						)),
						state.blocks.length || readonly
							? null
							: h("div", { class: "mle-empty" }, __("Click a block on the left, or drag it here.")),
					]),
					...pageFoot(size),
					place ? cornerView(place) : null,
					place
						? h("div", { class: `mle-page-end ${place.give && !place.beside ? "mle-end-above" : ""}`,
								style: { top: `${place.end}px` } },
							h("span", __("End of the page: what is below this line does not print")))
						: null,
				]),
			]);
		};

		// Edit: blocks to add, the letter, and the selected block's settings.
		const editView = () => {
			tick.value; // redraw when the form's own fields change
			return h("div", { class: "mle-col mle-shell" }, [
				!state.blocks.length && legacy && !readonly
					? h("div", { class: "mle-banner" }, [
							h("span", { class: "mle-muted" }, __("This letter was written before the editor.")),
							h("button", { class: "btn btn-xs btn-primary", type: "button", onClick: convert },
								__("Use it as the first block")),
						])
					: null,
				readonly
					? h("div", { class: "mle-work mle-alone" }, pageView())
					: h("div", { class: "mle-work" }, [paletteView(), pageView(), panelView()]),
			]);
		};

		// Layout: the blocks as cards of plain fields, one under another.
		const layoutView = () =>
			h("div", { class: "mle-col mle-layout" }, [
				moved.length ? h("div", { class: "mle-card mle-letterfields" }, movedFields()) : null,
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
				h("div", { class: "mle-list", ref: sortableList }, state.blocks.map((block, i) =>
					h("div", { class: "mle-card", key: block._key }, [
						h("div", { class: "mle-head" }, [
							h("span", { class: "mle-type" }, [
								readonly ? null : h("span", { class: "mle-grip", title: __("Drag to move") }, "⠿"),
								LABELS[block.block_type] || block.block_type,
							]),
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
						...cardBody(block, { readonly, frm }),
					]),
				)),
				readonly
					? null
					: h("div", { class: "mle-addrow" }, [
							h("div", { class: "mle-muted" }, __("Add a block")),
							...palette.value.map((item) =>
								h("button", { class: "btn btn-xs btn-default", type: "button", onClick: () => add(item) },
									`${item.is_group ? "▤" : "+"} ${tileLabel(item)}`),
							),
						]),
			]);

		// The text message, as a phone shows it, with how many messages it takes.
		const smsView = () => {
			const text = html.value || "";
			const { plain, messages } = smsCount(text);
			return h("div", { class: "mle-preview mle-sms" }, [
				h("div", { class: "mle-phone" }, h("div", { class: "mle-bubble" }, text)),
				h("p", { class: "mle-muted" }, [
					__("{0} characters, {1} text message(s).", [text.length, messages]),
					plain ? "" : ` ${__("Some characters, such as curly quotes or emoji, make each message shorter.")}`,
				]),
				frm.doc.publish_on_web && frm.doc.web_id
					? null
					: h("p", { class: "mle-muted" }, __("Publish the letter online to add its link.")),
				config.merge_fields.length
					? h("p", { class: "mle-muted" }, __("A text message says “friend” where the letter has a name, such as {first_name}. Type the person's own name there before you send it."))
					: null,
				h("div", { class: "mle-tools mle-sms-tools" }, [
					h("button", { type: "button", class: "btn btn-sm btn-default",
						onClick: () => frappe.utils.copy_to_clipboard(text) }, __("Copy text")),
					h("a", { class: "btn btn-sm btn-default", href: `sms:?&body=${encodeURIComponent(text)}` }, __("Open in Messages")),
				]),
			]);
		};

		// Preview: the letter as it will go out, drawn by the server.
		const previewView = () =>
			mode.value === "sms" ? smsView() : h("div", { class: "mle-preview" }, [
				h("iframe", { class: "mle-frame", sandbox: "allow-same-origin allow-popups", srcdoc:
					mode.value === "web"
						? `<html><body style="margin:0;padding:24px;background:#fff">${html.value}</body></html>`
						: html.value }),
			]);

		return () => h("div", { class: "mle" }, [
			topBar(),
			{ layout: layoutView, edit: editView, preview: previewView }[view.value](),
		]);
	},
};

// A QR code as a PNG file: drawn from its SVG onto a canvas, large enough to print.
function downloadQr(svg, fileName) {
	const image = new Image();
	image.onload = () => {
		const canvas = document.createElement("canvas");
		canvas.width = canvas.height = 1024;
		const context = canvas.getContext("2d");
		context.fillStyle = "#ffffff";
		context.fillRect(0, 0, canvas.width, canvas.height);
		context.imageSmoothingEnabled = false;
		context.drawImage(image, 0, 0, canvas.width, canvas.height);
		canvas.toBlob((blob) => {
			const link = document.createElement("a");
			link.href = URL.createObjectURL(blob);
			link.download = fileName;
			link.click();
			setTimeout(() => URL.revokeObjectURL(link.href), 1000);
		});
	};
	image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

// --- Mount ------------------------------------------------------------------------------------------------

function mount(el, { frm, config }) {
	addStyles();
	const api = { flush() {}, touch() {} };
	const app = createApp({ render: () => h(Editor, { frm, config, api }) });
	app.mount(el);
	return {
		flush: () => api.flush(),
		touch: () => api.touch(),
		unmount: () => app.unmount(),
	};
}

frappe.provide("missionsit");
missionsit.letter_editor = { mount };
