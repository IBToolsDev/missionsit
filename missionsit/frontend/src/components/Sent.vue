<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// What a form shows once it was sent. The form was much taller, so on a phone this could end up above the
// screen: it scrolls into view. The mission's own Thank You Message replaces the title, so what the visitor
// has to know goes in the text.
import { onMounted, ref } from 'vue'
import Drawing from '@/components/Drawing.vue'
import { site } from '@/data'

defineProps({
  title: { type: String, required: true },
  text: { type: String, default: '' },
  again: { type: String, required: true },
})
defineEmits(['again'])

const root = ref(null)
onMounted(() => root.value.scrollIntoView({ block: 'nearest' }))
</script>

<template>
  <div ref="root" class="scroll-my-24 rounded-6 p-5" role="status">
    <p class="done-line font-semibold text-sage"><Drawing name="done" />{{ site.data?.success_message || title }}</p>
    <p v-if="text" class="mt-1 text-sm text-ink-soft">{{ text }}</p>
    <button type="button" class="mt-3 text-sm font-semibold text-airmail hover:underline" @click="$emit('again')">{{ again }}</button>
  </div>
</template>
