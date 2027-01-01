// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// What the portal does for a desk Home it draws. The Homes are the desk's own scripts
// (public/js/module_home.island.js and overview_home.island.js); there the desk opens a list, a record or a
// form, and here the portal's pages do. What the portal has no page for opens in the desk, for an account
// that has one.
import { frappeRequest, toast } from 'frappe-ui'
// The library the desk draws its charts with, so a trend looks the same in both.
import { Chart } from 'frappe-charts/dist/frappe-charts.esm.js'
import 'frappe-charts/dist/frappe-charts.min.css'
import { listQuery, moduleOf, newRoute, recordPath } from '@/portal'
import { site } from '@/data'
import { iconSvg } from '@/icons'
import { links, money } from '@/utils'
import { __ } from '@/translation'

// The Homes call __() as the desk's pages do, without importing it.
window.__ = __

/** The shell for the Home of *module* (its slug). *router* is the app's. */
export function makeShell(module, router) {
  // The DocTypes the Home names that have a list here; get_home sends them with it.
  const lists = new Set()
  const hasDesk = () => Boolean(site.data?.user?.is_desk_user)
  const place = (doctype) => moduleOf(doctype, module) || (lists.has(doctype) ? module : null)
  const openDesk = (url) => hasDesk() && window.open(url, '_blank', 'noopener')

  return {
    icon: iconSvg,
    async xcall(method, args = {}, type = 'POST') {
      try {
        const data = await frappeRequest({ url: `/api/method/${method}`, params: args, method: type })
        for (const doctype of data?.lists || []) lists.add(doctype)
        return data
      } catch (error) {
        throw new Error(error.messages?.[0] || error.message || String(error))
      }
    },
    alert: (message, indicator) => (indicator === 'red' ? toast.error(message) : toast.success(message)),
    money: (value, currency) => money(Math.round(value || 0), currency),
    getChart: () => Chart,
    getFirstName: () => site.data?.user?.first_name || '',
    // Only for a browser that keeps pages off the clipboard, as on a site without https.
    copy: (text) => window.prompt(__('Copy link'), text),
    openList(doctype, filters) {
      const slug = place(doctype)
      if (slug) router.push({ path: `/portal/${slug}`, query: listQuery(doctype, filters) })
      else openDesk(links.deskList(doctype, filters))
    },
    openDoc(doctype, name) {
      const slug = place(doctype)
      if (slug) router.push(recordPath(slug, doctype, name))
      else openDesk(links.deskForm(doctype, name))
    },
    openSingle: (doctype) => openDesk(links.deskForm(doctype)),
    newDoc(doctype) {
      const slug = place(doctype)
      if (slug) router.push(newRoute(slug, doctype))
      else openDesk(links.deskForm(doctype, 'new'))
    },
    openModule: (sidebar) => router.push(`/portal/${sidebar.toLowerCase().replaceAll(' ', '-')}`),
  }
}
