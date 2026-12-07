<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The phone's tab bar: the website's main pages, or the Member Portal's, then More.
import { MobileNav, MobileNavItem } from 'frappe-ui'
import { isCurrent, useNavigation } from '@/layouts/navigation'

const emit = defineEmits(['more'])
const { route, inPortal, tabs, moreActive } = useNavigation()
</script>

<template>
  <MobileNav :aria-label="inPortal ? __('Member Portal') : __('Main')">
    <MobileNavItem
      v-for="tab in tabs"
      :key="tab.key"
      :label="tab.tab || tab.label"
      :route="tab.route"
      :active="isCurrent(tab, route)"
    >
      <template #default="{ active }">
        <span :class="[tab.icon, active ? 'text-airmail' : 'text-ink-soft/75']" class="block size-6" aria-hidden="true" />
      </template>
    </MobileNavItem>
    <MobileNavItem :label="__('More')" :active="moreActive" @click="emit('more')">
      <template #default="{ active }">
        <span :class="active ? 'text-airmail' : 'text-ink-soft/75'" class="lucide-menu block size-6" aria-hidden="true" />
      </template>
    </MobileNavItem>
  </MobileNav>
</template>
