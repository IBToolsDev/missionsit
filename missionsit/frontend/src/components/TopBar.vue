<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import AccountMenu from './AccountMenu.vue'
import { site } from '@/data'
import { HOME, isPortalRoute, WEBSITE } from '@/layouts/navigation'
import { links } from '@/utils'

// The site's title is the way home, so the menu starts with Missionaries. On a phone the
// tab bar takes over from this bar (see AppShell.vue); on a tablet it folds into a menu.
const nav = WEBSITE.filter((item) => item !== HOME)
const open = ref(false)
const route = useRoute()
watch(() => route.fullPath, () => (open.value = false))
</script>

<template>
  <header class="sticky top-0 z-20 border-b border-ink/10 bg-white/95 backdrop-blur">
    <div class="page flex h-16 items-center gap-4 md:gap-6" :class="isPortalRoute(route) && 'portal-page'">
      <RouterLink to="/" class="flex min-w-0 items-center gap-2.5" :aria-label="__('Home')">
        <span class="grid size-8 shrink-0 place-items-center rounded-full bg-airmail text-white" aria-hidden="true">
          <span class="lucide-globe size-[18px]" />
        </span>
        <span class="heading t-h4 truncate">{{ site.data?.title || __('Missions') }}</span>
      </RouterLink>

      <nav class="ml-2 hidden items-center gap-0.5 lg:flex" :aria-label="__('Main')">
        <RouterLink
          v-for="item in nav.slice(0, -1)"
          :key="item.key"
          :to="item.route"
          class="whitespace-nowrap rounded-3 px-2.5 py-2 text-sm font-medium text-ink-soft transition-colors hover:text-ink xl:px-3"
          active-class="!text-airmail"
        >
          {{ item.label }}
        </RouterLink>
      </nav>

      <div class="ml-auto flex shrink-0 items-center gap-3">
        <RouterLink
          to="/give"
          class="hidden rounded-full bg-harvest px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-harvest-dark sm:inline-flex"
        >
          {{ __('Give') }}
        </RouterLink>
        <AccountMenu v-if="site.data?.user" :user="site.data.user" />
        <a
          v-else-if="site.data"
          :href="links.signIn()"
          class="whitespace-nowrap rounded-full border border-ink/15 px-4 py-2 text-sm font-medium hover:border-airmail hover:text-airmail"
        >
          {{ __('Sign in') }}
        </a>
        <button
          type="button"
          class="grid size-9 place-items-center rounded-3 hover:bg-mist lg:hidden"
          :aria-expanded="open"
          aria-controls="mobile-nav"
          :aria-label="__('Menu')"
          @click="open = !open"
        >
          <span :class="open ? 'lucide-x' : 'lucide-menu'" class="size-5" aria-hidden="true" />
        </button>
      </div>
    </div>
    <nav v-if="open" id="mobile-nav" class="page border-t border-ink/10 py-2 lg:hidden" :aria-label="__('Main')">
      <RouterLink
        v-for="item in nav"
        :key="item.key"
        :to="item.route"
        class="block rounded-3 px-2 py-3 text-base font-medium"
        active-class="text-airmail"
      >
        {{ item.label }}
      </RouterLink>
    </nav>
  </header>
</template>
