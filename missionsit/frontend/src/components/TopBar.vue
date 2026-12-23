<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Dropdown } from 'frappe-ui'
import AccountMenu from './AccountMenu.vue'
import MenuLink from './MenuLink.vue'
import { site } from '@/data'
import { addedLinks, HOME, WEBSITE } from '@/layouts/navigation'
import { appPath, links } from '@/utils'

// The site's title is the way home, so the menu starts with Missionaries. On a phone the
// tab bar takes over from this bar (see AppShell.vue); on a tablet it folds into a menu.
const nav = WEBSITE.filter((item) => item !== HOME)
// The links an admin added follow it. The bar has room for two on a wide screen; the others, and all of
// them on a narrower one, are under More.
const added = computed(() => addedLinks('header'))
const inline = computed(() => (added.value.length > 2 ? [] : added.value))
const more = computed(() => added.value.map((link) => ({ label: link.label, onClick: () => follow(link) })))
const open = ref(false)
const route = useRoute()
const router = useRouter()
watch(() => route.fullPath, () => (open.value = false))

function follow(link) {
  if (appPath(link)) router.push(appPath(link))
  else if (link.new_tab) window.open(link.url, '_blank', 'noopener')
  else window.location.assign(link.url)
}
</script>

<template>
  <header class="sticky top-0 z-20 border-b border-ink/10 bg-white/95 backdrop-blur">
    <div class="page flex h-16 items-center gap-4 md:gap-6">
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
        <MenuLink
          v-for="link in inline"
          :key="link.url + link.label"
          :link="link"
          class="hidden max-w-36 truncate rounded-3 px-3 py-2 text-sm font-medium text-ink-soft transition-colors hover:text-ink aria-[current=page]:!text-airmail xl:block"
        />
        <Dropdown v-if="more.length" :options="more">
          <button type="button" class="flex items-center gap-1 rounded-3 px-2.5 py-2 text-sm font-medium text-ink-soft hover:text-ink" :class="{ 'xl:hidden': inline.length }">
            {{ __('More') }}<span class="lucide-chevron-down size-4" aria-hidden="true" />
          </button>
        </Dropdown>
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
      <MenuLink
        v-for="link in added"
        :key="link.url + link.label"
        :link="link"
        class="block rounded-3 px-2 py-3 text-base font-medium aria-[current=page]:text-airmail"
      />
    </nav>
  </header>
</template>
