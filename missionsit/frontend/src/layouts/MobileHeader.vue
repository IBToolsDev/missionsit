<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The phone's header bar, above the page. It names the website (or the Member Portal) while the
// page's own heading is in view, and the page once that heading has scrolled away. Pages about
// one thing (a missionary, a record) get a back button in place of the mark.
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { Avatar, PageHeaderBase, useShellScrolled } from 'frappe-ui'
import { site } from '@/data'
import { isPortalRoute } from '@/layouts/navigation'
import { siteTitle, useCurrentTitle } from '@/layouts/pageTitle'
import { links } from '@/utils'
import { __ } from '@/translation'

const emit = defineEmits(['account'])
const router = useRouter()
const route = router.currentRoute
const current = useCurrentTitle()
const scrolled = useShellScrolled({ threshold: 72 })

const top = computed(() => (isPortalRoute(route.value) ? __('Member Portal') : siteTitle.value))
const back = computed(() => {
  const to = route.value.meta.back
  return typeof to === 'function' ? to(route.value) : to
})
// A page with a back button is about one thing: name it from the start.
const showCurrent = computed(() => Boolean(current.value) && current.value !== top.value && (Boolean(back.value) || scrolled.value))

function goBack() {
  // Back through history when there is some in this app; after a cold load onto a deep link,
  // up to the page this one belongs to.
  if (window.history.state?.back) router.back()
  else router.push(back.value)
}
</script>

<template>
  <PageHeaderBase class="grid h-[52px] grid-cols-[4rem_minmax(0,1fr)_4rem] items-center border-b border-ink/10 bg-white px-1.5">
    <div class="flex">
      <button
        v-if="back"
        type="button"
        class="grid size-11 place-items-center rounded-full text-ink hover:bg-mist"
        :aria-label="__('Back')"
        @click="goBack"
      >
        <span class="lucide-chevron-left size-6" aria-hidden="true" />
      </button>
      <RouterLink v-else to="/" class="grid size-11 place-items-center rounded-full" :aria-label="__('{0} home', [siteTitle])">
        <span class="grid size-8 place-items-center rounded-full bg-airmail text-white" aria-hidden="true">
          <span class="lucide-globe size-[18px]" />
        </span>
      </RouterLink>
    </div>

    <p class="grid min-w-0 text-center">
      <span
        class="heading col-start-1 row-start-1 truncate text-[17px] transition-opacity duration-200"
        :class="showCurrent ? 'opacity-0' : 'opacity-100'"
        :aria-hidden="showCurrent"
      >
        {{ top }}
      </span>
      <span
        class="heading col-start-1 row-start-1 truncate text-[17px] transition-opacity duration-200"
        :class="showCurrent ? 'opacity-100' : 'opacity-0'"
        :aria-hidden="!showCurrent"
      >
        {{ current }}
      </span>
    </p>

    <div class="flex justify-end">
      <button
        v-if="site.data?.user"
        type="button"
        class="grid size-11 place-items-center rounded-full"
        :aria-label="__('Account and more for {0}', [site.data.user.full_name])"
        @click="emit('account')"
      >
        <Avatar :image="site.data.user.image" :label="site.data.user.full_name" size="md" />
      </button>
      <a
        v-else-if="site.data"
        :href="links.signIn(`/missions${route.fullPath}`)"
        class="rounded-full px-2.5 py-2 text-sm font-semibold text-airmail"
      >
        {{ __('Sign in') }}
      </a>
    </div>
  </PageHeaderBase>
</template>
