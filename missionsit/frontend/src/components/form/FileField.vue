<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A file or a picture: choose one, see it, or take it away.
import { ref } from 'vue'
import { messageOf } from '@/form/request'
import { upload } from '@/form/upload'
import { __ } from '@/translation'

const props = defineProps({
  model: { type: Object, required: true },
  df: { type: Object, required: true },
  value: { type: String, default: null },
  label: { type: String, default: '' },
})
const emit = defineEmits(['change'])
const input = ref(null)
const isSending = ref(false)
const problem = ref('')
const noPicture = ref(false)
const isImage = props.df.fieldtype === 'Attach Image'

async function send(event) {
  const [file] = event.target.files
  event.target.value = ''
  if (!file) return
  isSending.value = true
  problem.value = ''
  try {
    const { doctype, isNew, doc } = props.model
    const sent = await upload(file, { doctype, name: isNew ? null : doc.name, fieldname: props.df.fieldname })
    noPicture.value = false
    emit('change', sent.file_url)
  } catch (error) {
    problem.value = messageOf(error)
  }
  isSending.value = false
}
const nameOf = (url) => decodeURIComponent(url.split('/').pop())
const button = 'inline-flex items-center gap-1.5 rounded-full border border-ink/15 bg-white px-3.5 py-1.5 text-sm font-medium hover:border-airmail hover:text-airmail disabled:opacity-50'
</script>

<template>
  <div>
    <img v-if="isImage && value && !noPicture" :src="value" alt="" class="mb-2 max-h-48 rounded-6 border border-ink/10" @error="noPicture = true" />
    <div class="flex flex-wrap items-center gap-2">
      <a v-if="value" :href="value" target="_blank" rel="noopener" class="min-w-0 max-w-full truncate text-sm font-medium text-airmail hover:underline">{{ nameOf(value) }}</a>
      <button type="button" :class="button" :disabled="isSending" :aria-label="`${label}: ${value ? __('Change') : __('Choose a file')}`" @click="input.click()">
        <span class="lucide-upload size-4" aria-hidden="true" />{{ isSending ? __('Sending…') : value ? __('Change') : isImage ? __('Choose a picture') : __('Choose a file') }}
      </button>
      <button v-if="value" type="button" class="rounded-full px-2 py-1.5 text-sm font-medium text-ink-soft hover:text-[#B3261E]" @click="emit('change', null)">{{ __('Remove') }}</button>
    </div>
    <input ref="input" type="file" class="hidden" :accept="isImage ? 'image/*' : undefined" @change="send" />
    <p v-if="problem" class="mt-1 text-sm text-[#B3261E]" role="alert">{{ problem }}</p>
  </div>
</template>
