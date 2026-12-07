import { useEffect, useState } from 'react'
import { api } from '../api'
import { describeSource } from '../publications'
import type { PublicationSource } from '../types'

const inputClass = 'w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'
const btnPrimary = 'px-4 py-2 text-sm bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors disabled:opacity-40'

export interface Credentials {
  username: string
  password: string
}

interface Props {
  source: PublicationSource
  busy: boolean
  error: string | null
  /** Reads the same source again. */
  onFetch: (credentials: Credentials) => void
  /** Leaves the record's source for another one, such as a folder that has moved. */
  onChooseAnother: () => void
}

/** The source of the last version, to be read again for a new one. */
export default function RecordSourcePanel({ source, busy, error, onFetch, onChooseAnother }: Props) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')

  useEffect(() => {
    if (source.kind !== 'trapper') return
    api.trapperGetConfig()
      .then((config) => setUsername((current) => current || (config.user_name ?? '')))
      .catch(() => {})
  }, [source.kind])

  return (
    <div>
      <h4 className="text-lg font-semibold mb-1">Read the source again</h4>
      <p className="text-zinc-500 dark:text-zinc-400 mb-4 text-sm">The last version was read from:</p>
      <p className="mb-5 font-mono text-sm break-all">{describeSource(source)}</p>

      {source.kind === 'trapper' && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-5 max-w-xl">
          <div>
            <label className={labelClass} htmlFor="record-username">Trapper username</label>
            <input id="record-username" className={inputClass} value={username} onChange={(e) => setUsername(e.target.value)} />
          </div>
          <div>
            <label className={labelClass} htmlFor="record-password">Trapper password</label>
            <input id="record-password" type="password" className={inputClass} value={password} placeholder="Leave blank to use the saved one"
                   onChange={(e) => setPassword(e.target.value)} />
          </div>
        </div>
      )}

      {error && <p role="alert" className="mb-4 text-sm text-red-600 dark:text-red-400">{error}</p>}

      <div className="flex items-center gap-3">
        <button type="button" className={btnPrimary} disabled={busy} onClick={() => onFetch({ username, password })}>
          {busy ? 'Reading…' : 'Read it again'}
        </button>
        <button type="button" className={btnOutline} disabled={busy} onClick={onChooseAnother}>Choose a different source</button>
      </div>
    </div>
  )
}
