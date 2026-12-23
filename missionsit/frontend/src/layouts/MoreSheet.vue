<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The phone's More sheet: every page that is not a tab (the other side of the website and the
// Member Portal included), then the account.
import { Avatar, BottomSheet } from 'frappe-ui'
import MenuLink from '@/components/MenuLink.vue'
import { signOut, site } from '@/data'
import { isCurrent, useNavigation } from '@/layouts/navigation'
import { links } from '@/utils'

const open = defineModel('open', { type: Boolean, default: false })
const { route, sections } = useNavigation()

const row = 'flex min-h-12 items-center gap-3 rounded-4 px-2 text-[17px] text-ink hover:bg-mist'
</script>

<template>
  <BottomSheet v-model:open="open" :title="__('More')">
    <nav class="px-5 pb-8" :aria-label="__('More')">
      <section v-for="section in sections" :key="section.label" class="mt-5 first:mt-1">
        <h2 class="px-2 text-xs font-semibold uppercase tracking-wider text-ink-soft">{{ section.label }}</h2>
        <ul class="mt-1">
          <li v-for="item in section.items" :key="item.key">
            <RouterLink
              :to="item.route"
              :class="[row, isCurrent(item, route) && '!bg-airmail-tint !text-airmail']"
              :aria-current="isCurrent(item, route) ? 'page' : undefined"
              @click="open = false"
            >
              <span :class="item.icon" class="size-5 shrink-0 opacity-80" aria-hidden="true" />
              <span class="min-w-0 flex-1">{{ item.label }}</span>
            </RouterLink>
          </li>
          <li v-for="link in section.links || []" :key="link.url + link.label">
            <MenuLink :link="link" :class="[row, 'aria-[current=page]:!bg-airmail-tint aria-[current=page]:!text-airmail']" @click="open = false">
              <span class="lucide-file-text size-5 shrink-0 opacity-80" aria-hidden="true" />
              <span class="min-w-0 flex-1">{{ link.label }}</span>
            </MenuLink>
          </li>
        </ul>
      </section>

      <div v-if="site.data?.user" class="mt-6 border-t border-ink/10 pt-4">
        <div class="flex items-center gap-3 px-2">
          <Avatar :image="site.data.user.image" :label="site.data.user.full_name" size="xl" />
          <div class="min-w-0">
            <p class="truncate text-[17px] font-medium text-ink">{{ site.data.user.full_name }}</p>
            <p class="truncate text-sm text-ink-soft">{{ site.data.user.name }}</p>
          </div>
        </div>
        <ul class="mt-2">
          <li>
            <a :href="links.account" :class="row">
              <span class="lucide-user-round size-5 shrink-0 opacity-80" aria-hidden="true" />
              <span class="min-w-0 flex-1">{{ __('My Account') }}</span>
              <span class="lucide-arrow-up-right size-4 shrink-0 text-ink-soft" aria-hidden="true" />
            </a>
          </li>
          <li v-if="site.data.user.is_desk_user">
            <a :href="links.desk" :class="row">
              <span class="lucide-monitor size-5 shrink-0 opacity-80" aria-hidden="true" />
              <span class="min-w-0 flex-1">{{ __('Switch to desk') }}</span>
              <span class="lucide-arrow-up-right size-4 shrink-0 text-ink-soft" aria-hidden="true" />
            </a>
          </li>
        </ul>
        <button
          type="button"
          class="mt-4 flex min-h-11 w-full items-center justify-center gap-2 rounded-full border border-ink/15 text-[15px] font-medium text-ink hover:border-airmail hover:text-airmail"
          @click="signOut"
        >
          <span class="lucide-log-out size-4" aria-hidden="true" />{{ __('Sign out') }}
        </button>
      </div>

      <div v-else-if="site.data" class="mt-6 rounded-6 bg-mist p-4">
        <p class="text-[15px] leading-6 text-ink-soft">{{ __('Sign in to see your gifts, monthly giving and trips in the Member Portal.') }}</p>
        <a
          :href="links.signIn(`/missions${route.fullPath}`)"
          class="mt-3 flex min-h-11 items-center justify-center gap-2 rounded-full bg-airmail text-[15px] font-semibold text-white hover:bg-airmail-dark"
        >
          <span class="lucide-log-in size-4" aria-hidden="true" />{{ __('Sign in') }}
        </a>
      </div>
    </nav>
  </BottomSheet>
</template>
