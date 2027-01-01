<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The records that link to this one, in the groups of the desk's Connections, with a button to add to each.
import { newFormRoute } from '@/form/places'
import { listQuery, moduleOf } from '@/portal'

const props = defineProps({ groups: { type: Array, required: true }, module: { type: String, required: true } })
const listRoute = (link) => ({ path: `/portal/${moduleOf(link.doctype, props.module) || props.module}`, query: listQuery(link.doctype, link.filters) })
</script>

<template>
  <div class="space-y-4">
    <section v-for="group in groups" :key="group.label" class="rounded-6 border border-ink/10 bg-white p-4 sm:p-6">
      <h2 v-if="group.label" class="heading t-h4 mb-3">{{ group.label }}</h2>
      <ul class="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
        <li v-for="link in group.links" :key="link.doctype" class="flex items-center gap-1 rounded-4 border border-ink/10 hover:border-airmail">
          <RouterLink :to="listRoute(link)" class="flex min-w-0 flex-1 items-center gap-3 px-3 py-2.5 text-[15px]">
            <span class="min-w-0 flex-1 truncate font-medium">{{ link.label }}</span>
            <span class="rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums" :class="link.count ? 'bg-airmail-tint text-airmail' : 'bg-mist text-ink-soft'">{{ link.count }}</span>
          </RouterLink>
          <RouterLink v-if="link.can_create" :to="newFormRoute(link.doctype, link.filters)" class="mr-1 grid size-9 shrink-0 place-items-center rounded-4 text-ink-soft hover:bg-mist hover:text-airmail" :aria-label="__('New {0}', [link.label])">
            <span class="lucide-plus size-4" aria-hidden="true" />
          </RouterLink>
        </li>
      </ul>
    </section>
  </div>
</template>
