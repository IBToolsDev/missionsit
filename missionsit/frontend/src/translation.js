// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// The page's language and its messages. www/missions.py writes both onto the page ahead of the
// app's own script, so they are there when the first module runs and strings at module level
// can be translated too.
const messages = window.translations || {}

/** The visitor's language, for Intl dates and numbers: "es", "pt-BR". */
export const lang = window.lang || undefined

/** *message* in the visitor's language, with {0}, {1} filled from *replace*. The same as the
 * desk's __(), so `bench generate-pot-file` finds every call. */
export function __(message, replace, context) {
  if (typeof message !== 'string' || !message) return message
  let text = (context && messages[`${message}:${context}`]) || messages[message] || message
  if (replace) text = text.replace(/\{(\d+)\}/g, (match, index) => String(replace[index] ?? match))
  return text
}

// Lets a template call __() as it calls any other function.
export default {
  install(app) {
    app.config.globalProperties.__ = __
  },
}
