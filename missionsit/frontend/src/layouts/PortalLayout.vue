<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The Member Portal: sign in first, then a Home for each desk module your account can open, and your own
// giving. From a laptop up, a sidebar lists the modules, with the open one's lists in the sections of its desk
// menu; on a tablet the modules are a row above the page; on a phone, the tab bar and the More sheet lead to
// them (see AppShell.vue).
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import DeskIcon from '@/components/DeskIcon.vue'
import ModuleStamp from '@/components/ModuleStamp.vue'
import { loadPortalModules, portalModules, site } from '@/data'
import { MY_GIVING } from '@/layouts/navigation'
import { useIsMobile } from '@/layouts/useIsMobile'
import { listQuery } from '@/portal'
import { links } from '@/utils'

const isMobile = useIsMobile()
const route = useRoute()
watch(() => site.data?.user, loadPortalModules, { immediate: true })

// The list on screen, or the one that the record on screen belongs to.
const openList = computed(() => route.params.doctype || route.query.type)
const isOpen = (m) => route.params.module === m.slug
function sectionsOf(m) {
  const found = new Map()
  for (const d of m.doctypes) found.set(d.section, [...(found.get(d.section) || []), d])
  return [...found]
}

const item = 'flex items-center gap-2.5 rounded-4 px-2.5 py-1.5 text-[15px] font-medium text-ink-soft hover:bg-mist hover:text-ink'
</script>

<template>
  <div class="page portal-page pt-5 md:pt-8">
    <template v-if="site.data && !site.data.user">
      <h1 class="heading t-h1">{{ __('Member Portal') }}</h1>
      <p class="t-lead mt-3 max-w-xl text-ink-soft">
        {{ __('Sign in to see your gifts, monthly giving, trips and applications, and the parts of our work your account is part of.') }}
      </p>
      <a :href="links.signIn(`/missions${$route.fullPath}`)" class="mt-6 inline-flex rounded-full bg-airmail px-5 py-3 text-sm font-semibold text-white hover:bg-airmail-dark">
        {{ __('Sign in') }}
      </a>
    </template>

    <div v-else-if="site.data" class="portal-columns grid gap-6 lg:grid-cols-[14.5rem_minmax(0,1fr)] lg:gap-10">
      <nav v-if="!isMobile" :aria-label="__('Member Portal')" class="portal-menu -mx-4 overflow-x-auto px-4 lg:mx-0 lg:overflow-visible lg:px-0">
        <ul class="flex gap-1 lg:sticky lg:top-20 lg:block lg:max-h-[calc(100vh-6rem)] lg:space-y-0.5 lg:overflow-y-auto lg:pb-6 lg:pr-2">
          <li v-for="m in portalModules.data || []" :key="m.slug" class="module-ink" :class="`mit-module-home--${m.slug}`">
            <RouterLink :to="`/portal/${m.slug}`" :class="[item, isOpen(m) && 'module-open']" :aria-current="isOpen(m) && !openList ? 'page' : undefined">
              <ModuleStamp :module="m" small /><span class="whitespace-nowrap">{{ m.title }}</span>
            </RouterLink>
            <div v-if="isOpen(m)" class="mb-3 ml-[1.35rem] mt-1 hidden border-l border-ink/10 pl-3 lg:block">
              <template v-for="[section, lists] in sectionsOf(m)" :key="section">
                <p v-if="section" class="px-2 pb-0.5 pt-2.5 text-xs font-semibold text-ink-soft/80">{{ section }}</p>
                <RouterLink
                  v-for="d in lists"
                  :key="d.doctype"
                  :to="{ path: `/portal/${m.slug}`, query: listQuery(d.doctype, d.filters) }"
                  class="flex items-center gap-2 rounded-3 px-2 py-1 text-sm text-ink-soft hover:bg-mist hover:text-ink"
                  :class="openList === d.doctype && 'module-open font-semibold'"
                  :aria-current="openList === d.doctype ? 'page' : undefined"
                >
                  <DeskIcon :name="d.icon || 'list'" /><span class="min-w-0 truncate">{{ d.label }}</span>
                </RouterLink>
              </template>
            </div>
          </li>
          <li :class="portalModules.data?.length && 'lg:mt-3 lg:border-t lg:border-ink/10 lg:pt-3'">
            <RouterLink :to="MY_GIVING.route" :class="item" exact-active-class="!bg-airmail-tint !text-airmail">
              <span class="grid size-7 shrink-0 place-items-center" aria-hidden="true"><span :class="MY_GIVING.icon" class="size-[18px]" /></span>
              <span class="whitespace-nowrap">{{ MY_GIVING.label }}</span>
            </RouterLink>
          </li>
        </ul>
      </nav>
      <div class="min-w-0">
        <!-- Each record and each new form is a page of its own, so one never shows the values of another. -->
        <RouterView v-slot="{ Component }">
          <component :is="Component" :key="$route.params.doctype ? $route.path + JSON.stringify($route.query) : undefined" />
        </RouterView>
      </div>
    </div>
  </div>
</template>
