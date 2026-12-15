<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { watchEffect } from 'vue'
import { FrappeUIProvider } from 'frappe-ui'
import AppShell from '@/layouts/AppShell.vue'
import { siteTitle, useCurrentTitle } from '@/layouts/pageTitle'

// "Prayer Wall · Missions", or just "Missions" on the home page.
const current = useCurrentTitle()
watchEffect(() => {
  document.title = [...new Set([current.value, siteTitle.value].filter(Boolean))].join(' · ')
})
</script>

<template>
  <FrappeUIProvider>
    <AppShell />
  </FrappeUIProvider>
</template>
