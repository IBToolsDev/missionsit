// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Sends a file to the site. A file is private, for those who may read its record, unless the record goes out to
// readers who do not sign in (missionsit.reader_photos).
import { session } from '@/form/session'
import { __ } from '@/translation'

export async function upload(file, { doctype, name, fieldname, isPublic } = {}) {
  const form = new FormData()
  form.append('file', file, file.name)
  form.append('is_private', isPublic ?? (fieldname && file.type.startsWith('image/') && session.data?.boot.mit_reader_photos.includes(doctype)) ? 0 : 1)
  // A new record has no name yet: saving it takes over the files its fields name.
  if (name) {
    form.append('doctype', doctype)
    form.append('docname', name)
    if (fieldname) form.append('fieldname', fieldname)
  }
  const headers = { Accept: 'application/json' }
  if (window.csrf_token) headers['X-Frappe-CSRF-Token'] = window.csrf_token
  const response = await fetch('/api/method/upload_file', { method: 'POST', headers, body: form })
  const answer = await response.json().catch(() => ({}))
  if (!response.ok || !answer.message?.file_url) {
    const error = new Error(__('The file could not be sent.'))
    if (response.status === 413) error.message = __('The file is too large.')
    try {
      error.messages = JSON.parse(answer._server_messages || '[]').map((raw) => JSON.parse(raw).message)
    } catch {
      // The line above says enough.
    }
    throw error
  }
  return answer.message
}
