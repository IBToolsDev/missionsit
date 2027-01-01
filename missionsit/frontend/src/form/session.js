// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// What the forms need to know about the signed-in member: read once, then kept.
import { shallowReactive } from 'vue'
import { ask } from '@/form/request'

export const session = shallowReactive({ data: null })
let reading = null

export function loadSession() {
  reading ||= ask('missionsit.api.portal_forms.get_session')
    .then((data) => (session.data = data))
    .catch((error) => {
      reading = null
      throw error
    })
  return reading
}

export const can = (right, doctype) => Boolean(session.data?.[`can_${right}`]?.includes(doctype))
