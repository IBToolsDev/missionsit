// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

import { site } from '@/data'
import { __, lang } from '@/translation'

// An amount in *currency*, else in the site's own, in whole units. With *cents*, an amount that has
// cents shows them.
export function money(value, currency, cents = false) {
  const amount = Number(value || 0)
  try {
    return new Intl.NumberFormat(lang, {
      style: 'currency',
      currency: currency || site.data?.currency,
      ...(cents && !Number.isInteger(amount) ? {} : { maximumFractionDigits: 0 }),
    }).format(amount)
  } catch {
    return amount.toLocaleString(lang)
  }
}

export function day(iso, options = { day: 'numeric', month: 'short', year: 'numeric' }) {
  if (!iso) return ''
  return new Date(`${String(iso).slice(0, 10)}T00:00:00`).toLocaleDateString(lang, options)
}

export function percent(part, whole) {
  if (!whole) return 0
  return Math.max(0, Math.min(100, Math.round((Number(part || 0) / Number(whole)) * 100)))
}

// Where the existing server-rendered pages live; the web app links out to them.
export const links = {
  give: (slug, campaign) => `/donate/${encodeURIComponent(slug)}${campaign ? `?campaign=${encodeURIComponent(campaign)}` : ''}`,
  apply: (trip) => `/apply/${encodeURIComponent(trip)}`,
  signIn: (to = '/missions/portal') => `/login?redirect-to=${encodeURIComponent(to)}`,
  signUp: (to = '/missions/portal') => `${links.signIn(to)}#signup`,
  account: '/me',
  desk: '/desk',
}

// Where in the web app a link that an admin added goes. Nothing for one that leaves it or opens a new tab.
export function appPath(link) {
  return !link.new_tab && /^\/missions(\/|$)/.test(link.url) ? link.url.replace(/^\/missions\/?/, '/') : null
}

// How long ago a date was, in words: "today", "3 days ago", "2 weeks ago". Past two months it
// gives the date itself.
export function ago(iso) {
  if (!iso) return ''
  const then = new Date(`${String(iso).slice(0, 10)}T00:00:00`)
  const now = new Date()
  now.setHours(0, 0, 0, 0)
  const days = Math.round((now - then) / 86400000)
  if (days <= 0) return __('today')
  if (days === 1) return __('yesterday')
  if (days < 14) return __('{0} days ago', [days])
  if (days < 60) return __('{0} weeks ago', [Math.round(days / 7)])
  return __('on {0}', [day(iso)])
}

// How long a campaign still runs, up to the end of its last day. Nothing without an end date, or after it.
export function daysLeft(end) {
  if (!end) return ''
  const days = Math.floor((new Date(`${end}T23:59:59`) - new Date()) / 86400000)
  if (days < 0) return ''
  return days === 0 ? __('Ends today') : plural(days, __('1 day left'), __('{0} days left'))
}

// *one* when *n* is 1, else *many* with the number for {0}. Pass each whole phrase through __(),
// so a language can word it its own way: plural(n, __('1 church'), __('{0} churches')).
export function plural(n, one, many) {
  return n === 1 ? one : many.replace('{0}', Number(n || 0).toLocaleString(lang))
}
