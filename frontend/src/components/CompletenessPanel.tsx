import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Completeness } from '../types'

const LEVELS = [
  { id: 'required', title: 'Required', hint: 'Needed to publish.' },
  { id: 'recommended', title: 'Recommended', hint: 'Makes the record easier to find, cite and reuse.' },
  { id: 'advanced', title: 'Advanced', hint: 'For a record others can fully audit and reproduce.' },
] as const

interface Props {
  /** The working copy of the product, with what was just saved. */
  path: string
  productType: string
}

/** What the description of a product still lacks at each level. Only the required level blocks publishing: it is advice, so a
 * failure to read it says nothing. */
export default function CompletenessPanel({ path, productType }: Props) {
  const [data, setData] = useState<Completeness | null>(null)

  useEffect(() => {
    let current = true
    setData(null)
    Promise.resolve().then(() => api.completeness(path, productType)).then((answer) => { if (current) setData(answer) }).catch(() => { if (current) setData(null) })
    return () => { current = false }
  }, [path, productType])

  if (!data || data.findings.length === 0) return null
  const missing = data.findings.filter((f) => !f.present && f.level !== 'required').length
  return (
    <details className="mb-4 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-4 py-3">
      <summary className="cursor-pointer text-sm font-semibold text-zinc-800 dark:text-zinc-200">
        How complete the description is{missing > 0 ? ` · ${missing} ${missing === 1 ? 'suggestion' : 'suggestions'}` : ' · nothing missing'}
      </summary>
      <div className="mt-3 space-y-4">
        {LEVELS.map((level) => {
          const counts = data.levels.find((l) => l.level === level.id)
          const rows = data.findings.filter((f) => f.level === level.id)
          if (!counts || rows.length === 0) return null
          return (
            <div key={level.id}>
              <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                {level.title} <span className="font-mono text-xs font-normal text-zinc-500">{counts.met}/{counts.total}</span>
                <span className="ml-2 text-xs font-normal text-zinc-500 dark:text-zinc-400">{level.hint}</span>
              </p>
              <ul className="mt-1 space-y-0.5">
                {rows.map((row) => (
                  <li key={row.key} className={`text-sm ${row.present ? 'text-zinc-600 dark:text-zinc-400' : 'text-amber-700 dark:text-amber-400'}`}>
                    <span aria-hidden="true">{row.present ? '✓' : '✗'}</span>
                    <span className="sr-only">{row.present ? 'Has' : 'Lacks'}</span> {row.label}
                  </li>
                ))}
              </ul>
            </div>
          )
        })}
        <p className="text-xs text-zinc-500 dark:text-zinc-400">Only the required level has to be met. The rest is advice: edit the description to add it.</p>
      </div>
    </details>
  )
}
