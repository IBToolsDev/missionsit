// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

import { __, lang } from '@/translation'

// An amount in *currency*. Whole amounts show no cents.
export function money(value, currency) {
  const amount = Number(value || 0)
  try {
    return new Intl.NumberFormat(lang, {
      style: 'currency',
      currency: currency || 'USD',
      ...(Number.isInteger(amount) ? { maximumFractionDigits: 0 } : {}),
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

const deskSlug = (doctype) => doctype.toLowerCase().replaceAll(' ', '-')

// Where the existing server-rendered pages live; the web app links out to them.
export const links = {
  give: (slug) => `/donate/${encodeURIComponent(slug)}`,
  apply: (trip) => `/apply/${encodeURIComponent(trip)}`,
  signIn: (to = '/missions/portal') => `/login?redirect-to=${encodeURIComponent(to)}`,
  account: '/me',
  desk: '/desk',
  // A record's form in the desk, or a new one's; without a name, the form of a settings page.
  deskForm: (doctype, name) => `/desk/${deskSlug(doctype)}${name ? `/${encodeURIComponent(name)}` : ''}`,
  // A desk list with *filters*, each a value or [operator, value].
  deskList: (doctype, filters = {}) => {
    const query = Object.entries(filters || {}).map(([field, value]) => [field, Array.isArray(value) ? JSON.stringify(value) : value])
    return `/desk/${deskSlug(doctype)}?${new URLSearchParams(query)}`
  },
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

// *one* when *n* is 1, else *many* with the number for {0}. Pass each whole phrase through __(),
// so a language can word it its own way: plural(n, __('1 church'), __('{0} churches')).
export function plural(n, one, many) {
  return n === 1 ? one : many.replace('{0}', Number(n || 0).toLocaleString(lang))
}
