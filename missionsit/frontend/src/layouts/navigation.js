// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Every menu entry, for the desktop's top bar and portal sidebar and the phone's tabs and
// More sheet alike. Tailwind only draws the lucide classes written out in full, so each
// icon is spelled out here.
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { portalModules, site } from '@/data'
import { __ } from '@/translation'

// The public website.
export const HOME = { key: 'home', label: __('Home'), icon: 'lucide-house', route: '/', exact: true }
// Lit on the pages under it too: a missionary's profile, stories and photos, and a campaign.
export const MISSIONARIES = { key: 'missionaries', label: __('Missionaries'), icon: 'lucide-users-round', route: '/missionaries', names: ['Missionaries', 'Missionary', 'Story', 'Gallery'] }
export const PRAYER_WALL = { key: 'prayer-wall', label: __('Prayer Wall'), tab: __('Prayer'), icon: 'lucide-hand-heart', route: '/prayer-wall' }
export const DIRECTORY = { key: 'directory', label: __('Church Directory'), icon: 'lucide-church', route: '/directory' }
export const MARKETPLACE = { key: 'marketplace', label: __('Marketplace'), icon: 'lucide-store', route: '/marketplace' }
export const PUBLIC_TRIPS = { key: 'public-trips', label: __('Trips'), icon: 'lucide-plane', route: '/trips' }
export const GIVE = { key: 'give', label: __('Give'), icon: 'lucide-gift', route: '/give', names: ['Give', 'Campaign'] }
export const CONTACT = { key: 'contact', label: __('Contact us'), icon: 'lucide-mail', route: '/contact' }
export const WEBSITE = [HOME, MISSIONARIES, PRAYER_WALL, DIRECTORY, MARKETPLACE, PUBLIC_TRIPS, GIVE]

/** The contact form, while it is open. */
export const openForms = () => (site.data?.enable_contact_form ? [CONTACT] : [])

/** The links an admin added to the 'header' or the 'footer'. One to a section that the menu has
 * already in *entries* is not drawn twice. */
export function addedLinks(place, entries = WEBSITE) {
  const drawn = entries.map((item) => `/missions${item.route}`.replace(/\/$/, ''))
  return (site.data?.menu?.[place] || []).filter((link) => link.new_tab || !drawn.includes(link.url))
}

// The Member Portal.
export const MY_GIVING = { key: 'portal', label: __('My giving'), icon: 'lucide-heart-handshake', route: '/portal', exact: true }
export const TRIPS = { key: 'trips', label: __('Trips'), icon: 'lucide-plane', route: '/portal/trips' }
// Lit on the list of modules and on every module and record under it.
export const YOUR_WORK = { key: 'work', label: __('Your work'), icon: 'lucide-layout-grid', route: '/portal/work', names: ['Work', 'Module', 'Record'] }

// Desk icons this icon set lacks, drawn with the nearest one it has. The module icons come from
// the desk's sidebars at runtime, so tailwind.config.js keeps them in its safelist.
const MODULE_ICON = { 'hands-praying': 'heart' }
export const moduleIcon = (m) => `lucide-${MODULE_ICON[m.icon] || m.icon || 'folder'}`

/** Whether *item* is the page on screen: its own route or a path under it. */
export function isCurrent(item, route) {
  if (item.names) return item.names.includes(route.name)
  if (!item.route) return false
  if (item.exact) return route.path === item.route
  return route.path === item.route || route.path.startsWith(`${item.route}/`)
}

export function isPortalRoute(route) {
  return route.matched[0]?.path === '/portal'
}

/** Has the signed-in member any desk module to open? Before the list has loaded, desk users
 * almost always have one, so the tab is there from the start and does not jump in later. */
const hasWork = computed(() => {
  if (!site.data?.user) return false
  if (portalModules.data) return portalModules.data.length > 0
  return Boolean(site.data.user.is_desk_user)
})

/** The tabs and the More sheet for the page on screen. The website and the Member Portal each
 * have their own tabs; the More sheet holds everything else, the other side included. */
export function useNavigation() {
  const route = useRoute()
  const inPortal = computed(() => isPortalRoute(route))

  const tabs = computed(() =>
    inPortal.value ? [MY_GIVING, TRIPS, ...(hasWork.value ? [YOUR_WORK] : [])] : [HOME, MISSIONARIES, PRAYER_WALL, GIVE],
  )

  const sections = computed(() => {
    // A member has the trips in their portal.
    const website = [...WEBSITE.filter((item) => item !== PUBLIC_TRIPS || !site.data?.user), ...openForms()]
    const links = addedLinks('header', [...WEBSITE, ...openForms()])
    if (inPortal.value) return [{ label: __('Website'), items: website, links }]
    const portal = site.data?.user ? [MY_GIVING, TRIPS, ...(hasWork.value ? [YOUR_WORK] : [])] : []
    return [
      { label: __('Explore'), items: website.filter((item) => !tabs.value.includes(item)), links },
      { label: __('Member Portal'), items: portal },
    ].filter((section) => section.items.length)
  })

  // More lights up when the page on screen is one of its entries rather than a tab.
  const moreActive = computed(() => !tabs.value.some((tab) => isCurrent(tab, route)) && route.name !== 'NotFound')

  return { route, inPortal, tabs, sections, moreActive }
}
