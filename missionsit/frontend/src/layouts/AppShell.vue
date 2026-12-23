<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Two layouts, one per screen size. On a phone, an app: a header bar, the page, and a tab bar
// at the bottom with a More sheet for everything else. From a tablet up, a website: the top
// bar, the page, and the footer. The website and the Member Portal share both.
import { ref, watch } from 'vue'
import { MobileShell } from 'frappe-ui'
import Announcements from '@/components/Announcements.vue'
import SiteFooter from '@/components/SiteFooter.vue'
import TopBar from '@/components/TopBar.vue'
import { loadPortalModules, site } from '@/data'
import AppMobileNav from '@/layouts/AppMobileNav.vue'
import MobileHeader from '@/layouts/MobileHeader.vue'
import MoreSheet from '@/layouts/MoreSheet.vue'
import { useNavigation } from '@/layouts/navigation'
import PullToRefresh from '@/layouts/PullToRefresh.vue'
import { useIsMobile } from '@/layouts/useIsMobile'

const isMobile = useIsMobile()
const { route, inPortal } = useNavigation()
const moreOpen = ref(false)

// The More sheet lists the member's desk modules, so on a phone load them once someone is in.
watch([isMobile, () => site.data?.user], ([mobile, user]) => mobile && user && loadPortalModules(), { immediate: true })
// A sheet left open would cover the page the member just went to.
watch(() => route.fullPath, () => (moreOpen.value = false))
</script>

<template>
  <template v-if="isMobile">
    <MobileShell>
      <PullToRefresh />
      <MobileHeader @account="moreOpen = true" />
      <Announcements />
      <main id="main">
        <RouterView />
      </main>
      <SiteFooter v-if="!inPortal" class="!mt-16" />
      <template #nav>
        <AppMobileNav @more="moreOpen = true" />
      </template>
    </MobileShell>
    <MoreSheet v-model:open="moreOpen" />
  </template>

  <template v-else>
    <a href="#main" class="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-30 focus:rounded focus:bg-white focus:px-3 focus:py-2">
      {{ __('Skip to content') }}
    </a>
    <Announcements />
    <TopBar />
    <main id="main" class="min-h-[60vh]">
      <RouterView />
    </main>
    <SiteFooter />
  </template>
</template>
