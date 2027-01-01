// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Requests from a form. An error is shown once, where it happens, and marked so that whoever waits for the
// answer does not show it again.
import { frappeRequest, toast } from 'frappe-ui'

/** *html* as text: the server's messages are written for the desk, with tags. */
export function plain(html) {
  const box = document.createElement('template')
  box.innerHTML = String(html ?? '').replace(/<(br|\/p|\/li|\/div)\s*\/?>/gi, '$&\n')
  return box.content.textContent.replace(/\n{2,}/g, '\n').trim()
}

export const messageOf = (error) => plain((error?.messages?.length ? error.messages.join('<br>') : error?.message) || error)

export function showError(error) {
  if (error?.isShown) return
  toast.error(messageOf(error))
  if (error && typeof error === 'object') error.isShown = true
}

// What the server says beside its answer, such as "Two dates were moved".
function showNotes(messages) {
  for (const raw of messages) {
    try {
      const { message } = JSON.parse(raw)
      if (message) toast.info(plain(message))
    } catch {
      // Not a message for the reader.
    }
  }
}

/** The answer of *method*. Values that are lists or objects are sent as JSON, as the desk does. */
export function ask(method, args = {}, type = 'GET') {
  const params = {}
  for (const [key, value] of Object.entries(args)) {
    if (value === undefined || value === null) continue
    params[key] = typeof value === 'object' ? JSON.stringify(value) : value
  }
  return frappeRequest({ url: `/api/method/${method}`, params, method: type, onServerMessages: showNotes })
}
