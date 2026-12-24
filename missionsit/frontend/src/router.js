// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

import { nextTick } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import { shellScrollContainer } from 'frappe-ui'
import { __ } from '@/translation'

// meta.title names the page (in the tab's title, and in the phone's header once the page's own
// heading has scrolled away). meta.back is where the phone's back button goes when there is no
// history to go back through: a page about one thing goes up to the list it belongs to.
const routes = [
  { path: '/', name: 'Home', component: () => import('./pages/Home.vue') },
  { path: '/missionaries', name: 'Missionaries', component: () => import('./pages/Missionaries.vue'), meta: { title: __('Missionaries') } },
  {
    path: '/missionaries/:slug',
    name: 'Missionary',
    component: () => import('./pages/Missionary.vue'),
    props: true,
    meta: { title: __('Missionary'), back: '/missionaries' },
  },
  { path: '/stories/:name', name: 'Story', component: () => import('./pages/Story.vue'), props: true, meta: { title: __('Story'), back: '/missionaries' } },
  { path: '/galleries/:name', name: 'Gallery', component: () => import('./pages/Gallery.vue'), props: true, meta: { title: __('Photos'), back: '/missionaries' } },
  { path: '/prayer-wall', name: 'PrayerWall', component: () => import('./pages/PrayerWall.vue'), meta: { title: __('Prayer Wall') } },
  { path: '/directory', name: 'Directory', component: () => import('./pages/Directory.vue'), meta: { title: __('Church Directory') } },
  { path: '/marketplace', name: 'Marketplace', component: () => import('./pages/Marketplace.vue'), meta: { title: __('Marketplace') } },
  { path: '/trips', name: 'Trips', component: () => import('./pages/Trips.vue'), meta: { title: __('Trips') } },
  { path: '/contact', name: 'Contact', component: () => import('./pages/Contact.vue'), meta: { title: __('Contact us') } },
  { path: '/updates', name: 'Updates', component: () => import('./pages/Updates.vue'), meta: { title: __('Updates by email') } },
  { path: '/give', name: 'Give', component: () => import('./pages/Give.vue'), meta: { title: __('Give') } },
  { path: '/campaigns/:name', name: 'Campaign', component: () => import('./pages/Campaign.vue'), props: true, meta: { title: __('Campaign'), back: '/give' } },
  {
    path: '/portal',
    component: () => import('./layouts/PortalLayout.vue'),
    children: [
      { path: '', name: 'Portal', component: () => import('./pages/PortalHome.vue'), meta: { title: __('My giving') } },
      { path: 'trips', name: 'PortalTrips', component: () => import('./pages/Trips.vue'), meta: { title: __('Trips') } },
      { path: 'work', name: 'Work', component: () => import('./pages/PortalWork.vue'), meta: { title: __('Your work') } },
      {
        path: 'work/:module',
        name: 'Module',
        component: () => import('./pages/ModulePage.vue'),
        props: true,
        meta: { back: '/portal/work' },
      },
      {
        path: 'work/:module/:doctype/:name',
        name: 'Record',
        component: () => import('./pages/RecordPage.vue'),
        props: true,
        meta: {
          back: (route) => ({ name: 'Module', params: { module: route.params.module }, query: { type: route.params.doctype } }),
        },
      },
      // The modules were at /portal/:module, where Trips hid the module of that name; keep old links working.
      { path: ':module', redirect: (to) => ({ name: 'Module', params: to.params, query: to.query }) },
      { path: ':module/:doctype/:name', redirect: (to) => ({ name: 'Record', params: to.params }) },
    ],
  },
  { path: '/prayer', redirect: '/prayer-wall' },
  // The mission's own pages. mit_web_app_page.py keeps them off the addresses above.
  { path: '/:page', name: 'SitePage', component: () => import('./pages/SitePage.vue'), props: true },
  { path: '/:pathMatch(.*)*', name: 'NotFound', component: () => import('./pages/NotFound.vue'), meta: { title: __('Page not found') } },
]

// Pages that load their content after they open scroll to their own #hash once it has loaded
// (see scrollToHash.js); other hashes are on the page already.
const LOADS_THEN_SCROLLS = ['Trips', 'PortalTrips', 'PrayerWall', 'Marketplace', 'Give']

const router = createRouter({
  history: createWebHistory('/missions'),
  routes,
  scrollBehavior(to, from, saved) {
    const shell = shellScrollContainer.value
    if (shell) {
      scrollShell(shell, to, saved)
      return false
    }
    return saved || (to.hash ? (LOADS_THEN_SCROLLS.includes(to.name) ? false : { el: to.hash, top: 88 }) : { top: 0 })
  },
})

// On a phone the page scrolls inside the layout (frappe-ui's MobileShell), not the window, so
// the browser cannot put it back where it was on Back. Keep each page's place here instead.
const shellPlaces = new Map()
let restoring = 0

router.beforeEach((to, from) => {
  const shell = shellScrollContainer.value
  if (shell && from.matched.length) shellPlaces.set(from.fullPath, shell.scrollTop)
})

function scrollShell(shell, to, saved) {
  const attempt = ++restoring
  if (saved) {
    // Back or Forward: the page is loading its content again, so wait for it to be tall enough.
    const top = shellPlaces.get(to.fullPath) || 0
    const restore = (tries) => {
      if (attempt !== restoring) return
      shell.scrollTo({ top })
      if (shell.scrollTop < top - 1 && tries) setTimeout(() => restore(tries - 1), 50)
    }
    restore(30)
  } else if (to.hash) {
    if (LOADS_THEN_SCROLLS.includes(to.name)) return
    nextTick(() => document.getElementById(decodeURIComponent(to.hash.slice(1)))?.scrollIntoView({ block: 'start' }))
  } else {
    shell.scrollTo({ top: 0 })
  }
}

export default router
