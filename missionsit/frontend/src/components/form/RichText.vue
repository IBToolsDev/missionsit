<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Formatted text, in the desk's own editor.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { makeTextEditor } from '@/form/textEditor'

const props = defineProps({ value: { type: String, default: null }, label: { type: String, default: '' } })
const emit = defineEmits(['change'])
const root = ref(null)
let editor = null
let given = props.value

onMounted(() => {
  editor = makeTextEditor(root.value, { value: props.value, label: props.label })
  // Only what someone types is a change: opening a text never rewrites it.
  editor.quill.on('text-change', (_delta, _before, source) => {
    if (source === 'api') return
    given = editor.get() || null
    emit('change', given)
  })
})
watch(() => props.value, (now) => {
  if (now === given) return
  given = now
  editor?.set(now)
})
onBeforeUnmount(() => (editor = null))
</script>

<template>
  <div ref="root" class="rich-text rounded-4 border border-ink/15 bg-white focus-within:border-airmail focus-within:ring-2 focus-within:ring-airmail/20" />
</template>
