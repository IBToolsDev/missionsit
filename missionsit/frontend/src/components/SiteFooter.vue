<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { computed } from 'vue'
import MenuLink from '@/components/MenuLink.vue'
import { site } from '@/data'
import { addedLinks, HOME, openForms, WEBSITE } from '@/layouts/navigation'
import { __ } from '@/translation'

const PORTAL = { key: 'portal', label: __('Member Portal'), route: '/portal' }
const entries = computed(() => [...WEBSITE.filter((item) => item !== HOME), PORTAL, ...openForms()])
</script>

<template>
  <footer class="mt-24 bg-ink text-white/80">
    <div class="page grid gap-10 py-14 md:grid-cols-[2fr_1fr_1fr]">
      <div>
        <p class="heading t-h3 text-white">{{ site.data?.title || __('Missions') }}</p>
        <p class="mt-3 max-w-sm text-sm leading-6">
          {{ site.data?.footer || __('Sending missionaries, and the people who stand behind them.') }}
        </p>
      </div>
      <nav :aria-label="__('Footer')" class="grid content-start gap-2 text-sm">
        <RouterLink v-for="item in entries" :key="item.key" :to="item.route" class="hover:text-white">{{ item.label }}</RouterLink>
        <MenuLink v-for="link in addedLinks('footer', entries)" :key="link.url + link.label" :link="link" class="hover:text-white" />
      </nav>
      <p class="text-sm leading-6 text-white/60">
        {{ __('"Go ye into all the world, and preach the gospel to every creature."') }}
        <span class="block">{{ __('Mark 16:15') }}</span>
      </p>
    </div>
  </footer>
</template>
