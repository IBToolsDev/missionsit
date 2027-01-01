// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// The questions and small forms that a page or a desk script opens. FormDialogs.vue draws them, the last on top.
import { markRaw, shallowReactive } from 'vue'
import { createModel } from '@/form/model'

export const dialogs = shallowReactive([])

export function openDialog(dialog) {
  const entry = { id: Symbol('dialog'), ...dialog }
  dialogs.push(entry)
  entry.close = () => {
    const at = dialogs.findIndex((other) => other.id === entry.id)
    if (at >= 0) dialogs.splice(at, 1)
  }
  return entry
}

/** Ask *message*, and answer whether the member said yes. */
export const confirm = (message, { yes, danger = false } = {}) =>
  new Promise((resolve) => openDialog({ kind: 'confirm', message, yes, danger, onYes: () => resolve(true), onClose: () => resolve(false) }))

export const tell = (message, title) => openDialog({ kind: 'message', message, title })

/** A dialog with *fields* as the desk writes them. *onSubmit* gets the values. */
export function askFor({ fields, title, label, other, onOther, onSubmit, closeFirst = true }) {
  const list = (Array.isArray(fields) ? fields : [fields]).map((df) => ({
    ...df,
    options: Array.isArray(df.options) ? df.options.map((o) => o.value ?? o).join('\n') : df.options,
  }))
  const model = markRaw(createModel({ doctype: '', fields: list, doc: Object.fromEntries(list.map((df) => [df.fieldname, df.default ?? null])) }))
  return { model, open: () => openDialog({ kind: 'form', title, label, other, onOther, model, onSubmit, closeFirst }) }
}
