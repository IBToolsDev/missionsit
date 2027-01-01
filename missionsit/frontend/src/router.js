// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

import { nextTick } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import { shellScrollContainer } from 'frappe-ui'
import { __ } from '@/translation'
import { OVERVIEW } from '@/portal'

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
  { path: '/trips', name: 'Trips', component: () => import('./pages/Trips.vue'), meta: { title: __('Trips') } },
  { path: '/prayer-wall', name: 'PrayerWall', component: () => import('./pages/PrayerWall.vue'), meta: { title: __('Prayer Wall') } },
  { path: '/directory', name: 'Directory', component: () => import('./pages/Directory.vue'), meta: { title: __('Church Directory') } },
  { path: '/marketplace', name: 'Marketplace', component: () => import('./pages/Marketplace.vue'), meta: { title: __('Marketplace') } },
  { path: '/give', name: 'Give', component: () => import('./pages/Give.vue'), meta: { title: __('Give') } },
  {
    path: '/portal',
    component: () => import('./layouts/PortalLayout.vue'),
    children: [
      { path: '', name: 'Portal', component: () => import('./pages/PortalStart.vue'), meta: { title: __('Member Portal') } },
      { path: 'giving', name: 'Giving', component: () => import('./pages/PortalHome.vue'), meta: { title: __('My giving') } },
      { path: 'work', name: 'Work', component: () => import('./pages/PortalWork.vue'), meta: { title: __('Your work') } },
      {
        path: ':module',
        name: 'Module',
        component: () => import('./pages/ModulePage.vue'),
        props: true,
        // Trips was a portal page once; a link to one trip there still opens it on the website.
        beforeEnter: (to) => (to.params.module === 'trips' && to.hash ? { path: '/trips', hash: to.hash } : true),
        // From a list up to its module's Home, and from there to the modules. The Overview is a tab.
        meta: { back: (route) => (route.query.type ? `/portal/${route.params.module}` : route.params.module === OVERVIEW ? null : '/portal/work') },
      },
      {
        path: ':module/:doctype/new',
        name: 'NewRecord',
        component: () => import('./pages/RecordPage.vue'),
        props: true,
        meta: { back: (route) => ({ path: `/portal/${route.params.module}`, query: { type: route.params.doctype } }) },
      },
      {
        path: ':module/:doctype/:name',
        name: 'Record',
        component: () => import('./pages/RecordPage.vue'),
        props: true,
        meta: { back: (route) => ({ path: `/portal/${route.params.module}`, query: { type: route.params.doctype } }) },
      },
    ],
  },
  { path: '/prayer', redirect: '/prayer-wall' },
  { path: '/:pathMatch(.*)*', name: 'NotFound', component: () => import('./pages/NotFound.vue'), meta: { title: __('Page not found') } },
]

// Pages that load their content after they open scroll to their own #hash once it has loaded
// (see scrollToHash.js); other hashes are on the page already.
const LOADS_THEN_SCROLLS = ['Trips', 'PrayerWall', 'Marketplace']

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
