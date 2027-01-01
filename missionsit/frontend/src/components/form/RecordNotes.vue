<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Under a record's fields: its files and, for an account with the desk, the comments on it.
import { ref } from 'vue'
import { confirm } from '@/form/dialogs'
import { ask, showError } from '@/form/request'
import { session } from '@/form/session'
import { upload } from '@/form/upload'
import { __ } from '@/translation'
import { ago } from '@/utils'

const props = defineProps({
  doctype: { type: String, required: true },
  name: { type: String, required: true },
  related: { type: Object, required: true },
  canWrite: { type: Boolean, default: false },
})
const emit = defineEmits(['change'])
const input = ref(null)
const isBusy = ref(false)
const comment = ref('')

async function run(job) {
  isBusy.value = true
  try {
    await job()
    emit('change')
  } catch (error) {
    showError(error)
  }
  isBusy.value = false
}
function send(event) {
  const files = [...event.target.files]
  event.target.value = ''
  if (!files.length) return
  run(async () => {
    for (const file of files) await upload(file, { doctype: props.doctype, name: props.name })
  })
}
async function remove(file) {
  if (!(await confirm(__('Delete the file {0}?', [file.file_name]), { yes: __('Delete'), danger: true }))) return
  run(() => ask('frappe.desk.form.utils.remove_attach', { fid: file.name, dn: props.name, dt: props.doctype }, 'POST'))
}
function addComment() {
  const text = comment.value.trim()
  if (!text) return
  const box = document.createElement('div')
  box.textContent = text
  run(async () => {
    await ask(
      'frappe.desk.form.utils.add_comment',
      {
        reference_doctype: props.doctype,
        reference_name: props.name,
        content: `<p>${box.innerHTML.replaceAll('\n', '<br>')}</p>`,
        comment_email: session.data.user,
        comment_by: session.data.full_name,
      },
      'POST',
    )
    comment.value = ''
  })
}
</script>

<template>
  <div class="grid gap-4 md:grid-cols-2">
    <section v-if="canWrite || related.attachments.length" class="rounded-6 border border-ink/10 bg-white p-4 sm:p-6">
      <h2 class="heading t-h4">{{ __('Files') }}</h2>
      <ul v-if="related.attachments.length" class="mt-3 divide-y divide-ink/10">
        <li v-for="file in related.attachments" :key="file.name" class="flex items-center gap-2 py-2">
          <span class="lucide-paperclip size-4 shrink-0 text-ink-soft" aria-hidden="true" />
          <a :href="file.file_url" target="_blank" rel="noopener" class="min-w-0 flex-1 truncate text-[15px] font-medium text-airmail hover:underline">{{ file.file_name }}</a>
          <span v-if="file.is_private" class="lucide-lock size-3.5 shrink-0 text-ink-soft" role="img" :aria-label="__('Private')" />
          <button v-if="canWrite" type="button" class="grid size-8 place-items-center rounded-4 text-ink-soft hover:bg-[#FBEAEA] hover:text-[#B3261E]" :aria-label="__('Delete {0}', [file.file_name])" @click="remove(file)">
            <span class="lucide-trash-2 size-4" aria-hidden="true" />
          </button>
        </li>
      </ul>
      <p v-else class="mt-2 text-sm text-ink-soft">{{ __('No files yet.') }}</p>
      <template v-if="canWrite">
        <button type="button" class="mt-3 inline-flex items-center gap-1.5 rounded-full border border-ink/15 px-3.5 py-1.5 text-sm font-medium hover:border-airmail hover:text-airmail disabled:opacity-50" :disabled="isBusy" @click="input.click()">
          <span class="lucide-upload size-4" aria-hidden="true" />{{ isBusy ? __('Sending…') : __('Add files') }}
        </button>
        <input ref="input" type="file" multiple class="hidden" @change="send" />
      </template>
    </section>

    <section v-if="related.comments" class="rounded-6 border border-ink/10 bg-white p-4 sm:p-6">
      <h2 class="heading t-h4">{{ __('Comments') }}</h2>
      <form class="mt-3" @submit.prevent="addComment">
        <label>
          <span class="sr-only">{{ __('Write a comment') }}</span>
          <textarea v-model="comment" class="field grow-with-text" rows="2" :placeholder="__('Write a comment')" />
        </label>
        <button v-if="comment.trim()" type="submit" class="mt-2 rounded-full bg-airmail px-4 py-1.5 text-sm font-semibold text-white hover:bg-airmail-dark disabled:opacity-50" :disabled="isBusy">{{ __('Add comment') }}</button>
      </form>
      <ul class="mt-3 divide-y divide-ink/10">
        <li v-for="c in related.comments" :key="c.name" class="py-3">
          <p class="text-sm"><span class="font-semibold text-ink">{{ c.comment_by || c.comment_email }}</span> <span class="text-ink-soft">{{ ago(c.creation) }}</span></p>
          <div class="prose-ink !text-[15px]" v-html="c.content" />
        </li>
      </ul>
    </section>
  </div>
</template>
