<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The Member Portal: sign in first, then your giving, trips, and a page for each desk module
// your account can open. From a tablet up, a sidebar lists them; on a phone, the tab bar and
// the More sheet do (see AppShell.vue).
import { watch } from 'vue'
import { loadPortalModules, portalModules, site } from '@/data'
import { moduleIcon, MY_GIVING, TRIPS } from '@/layouts/navigation'
import { useIsMobile } from '@/layouts/useIsMobile'
import { links } from '@/utils'

const isMobile = useIsMobile()
watch(() => site.data?.user, loadPortalModules, { immediate: true })

const link =
  'flex items-center gap-2.5 rounded-4 px-3 py-2 text-[15px] font-medium text-ink-soft hover:bg-mist hover:text-ink'
const active = '!bg-airmail-tint !text-airmail'
</script>

<template>
  <div class="page pt-6 md:pt-10">
    <template v-if="site.data && !site.data.user">
      <h1 class="heading t-h1">{{ __('Member Portal') }}</h1>
      <p class="t-lead mt-3 max-w-xl text-ink-soft">
        {{ __('Sign in to see your gifts, monthly giving, trips and applications, and the parts of our work your account is part of.') }}
      </p>
      <div class="mt-6 flex flex-wrap items-center gap-3">
        <a :href="links.signIn(`/missions${$route.fullPath}`)" class="inline-flex rounded-full bg-airmail px-5 py-3 text-sm font-semibold text-white hover:bg-airmail-dark">
          {{ __('Sign in') }}
        </a>
        <a v-if="site.data.enable_signups" :href="links.signUp(`/missions${$route.fullPath}`)" class="inline-flex rounded-full border border-ink/15 px-5 py-3 text-sm font-semibold hover:border-airmail hover:text-airmail">
          {{ __('Make an account') }}
        </a>
      </div>
    </template>

    <div v-else-if="site.data" class="grid gap-8 lg:grid-cols-[14rem_minmax(0,1fr)]">
      <nav v-if="!isMobile" :aria-label="__('Member Portal')" class="-mx-4 overflow-x-auto px-4 lg:mx-0 lg:overflow-visible lg:px-0">
        <ul class="flex gap-1 lg:sticky lg:top-24 lg:grid">
          <li v-for="item in [MY_GIVING, TRIPS]" :key="item.key">
            <RouterLink :to="item.route" :class="link" v-bind="item.exact ? { exactActiveClass: active } : { activeClass: active }">
              <span :class="item.icon" class="size-4 shrink-0" aria-hidden="true" /><span class="whitespace-nowrap">{{ item.label }}</span>
            </RouterLink>
          </li>
          <li v-if="portalModules.data?.length" class="hidden px-3 pb-1 pt-4 lg:block">
            <RouterLink to="/portal/work" class="text-xs font-semibold text-ink-soft hover:text-airmail">{{ __('Your work') }}</RouterLink>
          </li>
          <li v-for="m in portalModules.data || []" :key="m.slug">
            <RouterLink :to="`/portal/work/${m.slug}`" :class="link" :active-class="active">
              <span :class="moduleIcon(m)" class="size-4 shrink-0" aria-hidden="true" />
              <span class="whitespace-nowrap">{{ m.title }}</span>
            </RouterLink>
          </li>
        </ul>
      </nav>
      <div class="min-w-0">
        <RouterView />
      </div>
    </div>
  </div>
</template>
