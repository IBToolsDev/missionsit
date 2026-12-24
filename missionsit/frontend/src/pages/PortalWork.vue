<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The desk modules the member can open, one row each. On a phone this is the Your work tab;
// from a tablet up the portal's sidebar lists the same modules.
import Drawing from '@/components/Drawing.vue'
import Loading from '@/components/Loading.vue'
import { portalModules, readOnPull } from '@/data'
import { moduleIcon } from '@/layouts/navigation'

readOnPull(portalModules)
</script>

<template>
  <div>
    <h1 class="heading t-h1">{{ __('Your work') }}</h1>
    <p class="mt-3 max-w-xl t-lead text-ink-soft">{{ __('The parts of our work your account can open. Each one lists its records, read-only.') }}</p>

    <Loading v-if="portalModules.loading && !portalModules.data" />
    <ul v-else-if="portalModules.data?.length" class="mt-8 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <li v-for="m in portalModules.data" :key="m.slug">
        <RouterLink :to="`/portal/work/${m.slug}`" class="group flex h-full items-center gap-4 rounded-6 border border-ink/10 p-4 hover:border-airmail">
          <span class="grid size-11 shrink-0 place-items-center rounded-full bg-airmail-tint text-airmail" aria-hidden="true">
            <span :class="moduleIcon(m)" class="size-5" />
          </span>
          <span class="min-w-0 flex-1">
            <span class="heading t-h4 block group-hover:text-airmail">{{ m.title }}</span>
            <span class="mt-0.5 block truncate text-sm text-ink-soft">{{ m.doctypes.map((d) => d.label).join(', ') }}</span>
          </span>
          <span class="lucide-chevron-right size-5 shrink-0 text-ink-soft" aria-hidden="true" />
        </RouterLink>
      </li>
    </ul>
    <div v-else class="mt-8 rounded-6 border border-dashed border-ink/15 px-6 py-10 text-center">
      <Drawing name="passport" />
      <p class="mt-5 font-medium text-ink">{{ __('Nothing here for your account.') }}</p>
      <p class="mt-1 text-sm text-ink-soft">{{ __('Ask the office if you think there should be.') }}</p>
    </div>
  </div>
</template>
