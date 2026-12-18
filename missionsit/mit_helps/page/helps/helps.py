# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Helps home, read by the shared module home island.

The questions people ask, answered on the page and searchable, then the longer how-to
articles, and for editors the answers still to write or publish.
"""

import frappe
from frappe import _

from missionsit import module_home as mh

FAQ = "Mit Helps Faq"
ARTICLE = "Help Article"


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	faqs = mh.rows(
		FAQ,
		{"is_published": 1},
		["name", "question", "answer", "category", "sort_order"],
		order_by="sort_order asc, creation asc",
	)
	articles = mh.count(ARTICLE, {"published": 1})
	categories = {f.category for f in faqs if f.category}

	if faqs:
		headline = _("Ask away. {0} questions are answered here.").format(len(faqs))
	else:
		headline = _("No answers published yet. Write the first one.")

	return mh.home(
		module="helps",
		title=_("Helps"),
		icon="life-buoy",
		sidebar="Helps",
		lede=_("How-to articles and frequently asked questions for missionaries using MissionsIT."),
		headline=headline,
		stats=[
			mh.stat(_("Answered questions"), len(faqs), FAQ, {"is_published": 1}, hint=_("published")),
			mh.stat(_("How-to articles"), articles, ARTICLE, {"published": 1}, hint=_("published")),
			mh.stat(_("Topics"), len(categories), hint=_("that questions are sorted into")),
			mh.stat(
				_("In draft"),
				mh.count(FAQ, {"is_published": 0}) + mh.count(ARTICLE, {"published": 0}),
				hint=_("questions and articles not published"),
			),
			mh.stat(
				_("Added this month"),
				mh.count(FAQ, {"creation": [">=", mh.days_ago(30)]})
				+ mh.count(ARTICLE, {"creation": [">=", mh.days_ago(30)]}),
				hint=_("new questions and articles"),
			),
		],
		actions=[
			mh.action(_("New question"), FAQ, "plus", primary=True),
			mh.action(_("New article"), ARTICLE, "book-open"),
		],
		attention_rows=[
			mh.attention(_("Questions not yet published"), FAQ, {"is_published": 0}, "eye-off")
			if frappe.has_permission(FAQ, "write")
			else None,
			mh.attention(
				_("Published questions with no answer"),
				FAQ,
				{"is_published": 1, "answer": ["is", "not set"]},
				"message-circle-question",
			)
			if frappe.has_permission(FAQ, "write")
			else None,
			mh.attention(_("Articles not yet published"), ARTICLE, {"published": 0}, "file-pen")
			if mh.can_read(ARTICLE) and frappe.has_permission(ARTICLE, "write")
			else None,
		],
		sections=[
			mh.section(
				"faq",
				"faq",
				_("Questions and answers"),
				area="full",
				rows=[
					{
						"name": f.name,
						"doctype": FAQ,
						"question": f.question,
						"answer": f.answer or "",
						"text": mh.excerpt(f.answer, 2000),
						"category": f.category,
					}
					for f in faqs
					if f.question
				],
				empty=_("No questions are published yet."),
			),
			_articles(),
		],
	)


def _articles() -> dict:
	found = mh.rows(
		ARTICLE,
		{"published": 1},
		["name", "title", "category", "level", "modified"],
		order_by="modified desc",
		limit=8,
	)
	return mh.section(
		"list",
		"articles",
		_("How-to articles"),
		area="full",
		rows=[
			mh.row(
				a.title,
				ARTICLE,
				a.name,
				meta=mh.join(a.category, _(a.level) if a.level else ""),
				date=mh.iso(a.modified),
			)
			for a in found
		],
		empty=_("No how-to articles are published yet."),
		more=mh.more(_("All articles"), ARTICLE),
	)
