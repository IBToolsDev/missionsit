<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A page of the mission's own, such as About Us, at its own web address.
import { computed, watch } from 'vue'
import PageState from '@/components/PageState.vue'
import { pageResource } from '@/data'
import { usePageTitle } from '@/layouts/pageTitle'
import NotFound from '@/pages/NotFound.vue'
import { __ } from '@/translation'

const props = defineProps({ page: { type: String, required: true } })
const res = pageResource('get_page', { route: props.page })
// Moving from one page to another reuses this one, so fetch the new one.
watch(
  () => props.page,
  (route) => res.submit({ route }),
)
const missing = computed(() => res.error?.exc_type === 'DoesNotExistError')
usePageTitle(() => (missing.value ? __('Page not found') : res.data?.title))
</script>

<template>
  <NotFound v-if="missing" />
  <article v-else class="page pt-12">
    <PageState :resource="res" v-slot="{ data }">
      <h1 class="heading t-h1">{{ data.title }}</h1>
      <p v-if="data.summary" class="mt-3 max-w-2xl t-lead text-ink-soft">{{ data.summary }}</p>
      <img v-if="data.image" :src="data.image" alt="" class="mt-8 max-h-[26rem] w-full rounded-7 object-cover" />
      <div class="prose-ink mt-8" v-html="data.content" />
    </PageState>
  </article>
</template>
