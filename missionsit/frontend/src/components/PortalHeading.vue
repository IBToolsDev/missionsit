<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The head of a list or a record: the module's stamp, the way back to its Home, and the title. Buttons go in
// the default slot, and a short line under the title in `note`.
import { RouterLink } from 'vue-router'
import ModuleStamp from '@/components/ModuleStamp.vue'

defineProps({
  module: { type: Object, default: null },
  title: { type: String, required: true },
  // The list a record belongs to: { label, to }.
  list: { type: Object, default: null },
})
</script>

<template>
  <header class="flex flex-wrap items-start justify-between gap-4">
    <div class="flex min-w-0 items-start gap-4">
      <ModuleStamp v-if="module" :module="module" class="mt-1 hidden sm:block" />
      <div class="min-w-0">
        <nav v-if="module" class="flex flex-wrap items-center gap-1 text-sm font-medium text-ink-soft" :aria-label="__('Where this is')">
          <RouterLink :to="`/portal/${module.slug}`" class="hover:text-airmail">{{ module.title }}</RouterLink>
          <template v-if="list">
            <span class="lucide-chevron-right size-3.5" aria-hidden="true" />
            <RouterLink :to="list.to" class="hover:text-airmail">{{ list.label }}</RouterLink>
          </template>
        </nav>
        <h1 class="heading t-h2 mt-0.5 break-words">{{ title }}</h1>
        <p v-if="$slots.note" class="mt-1 text-sm text-ink-soft"><slot name="note" /></p>
      </div>
    </div>
    <div v-if="$slots.default" class="flex flex-wrap gap-2"><slot /></div>
  </header>
</template>
