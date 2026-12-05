import { useEffect, useState } from 'react'
import { api } from '../api'
import type { AgoutiDownloadSelection, AgoutiProject } from '../types'

const inputClass = 'w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-1 focus:ring-blue-500 font-mono'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1'

interface Props {
  /** Called with what to download once a project is chosen, or `null` while there is none. */
  onSelectionChange: (selection: AgoutiDownloadSelection | null) => void
}

export default function AgoutiConnectionForm({ onSelectionChange }: Props) {
  const [url, setUrl] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [hasSavedKey, setHasSavedKey] = useState(false)
  const [connecting, setConnecting] = useState(false)
  const [error, setError] = useState('')
  const [projects, setProjects] = useState<AgoutiProject[] | null>(null)
  const [projectId, setProjectId] = useState('')

  useEffect(() => {
    api.agoutiGetConfig()
      .then((config) => {
        setUrl((current) => current || config.base_url)
        setHasSavedKey(config.has_api_key)
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    onSelectionChange(projectId ? { url, apiKey, projectId } : null)
  }, [projectId, url, apiKey, onSelectionChange])

  function change(set: (value: string) => void, value: string) {
    set(value)
    setProjects(null)
    setProjectId('')
    setError('')
  }

  const canConnect = url !== '' && (apiKey !== '' || hasSavedKey) && !connecting

  async function connect() {
    setConnecting(true)
    setError('')
    try {
      const { results } = await api.agoutiProjects(url, apiKey)
      setProjects(results)
      setHasSavedKey(true) // the backend saves a connection that works
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not connect to Agouti.')
    } finally {
      setConnecting(false)
    }
  }

  return (
    <div>
      <div className="mb-4">
        <label className={labelClass} htmlFor="agouti-url">Agouti API URL</label>
        <input id="agouti-url" className={inputClass} value={url} onChange={(e) => change(setUrl, e.target.value)} />
      </div>
      <div className="mb-4">
        <label className={labelClass} htmlFor="agouti-key">API key</label>
        <input
          id="agouti-key" type="password" className={inputClass} placeholder="••••••••" autoComplete="off"
          value={apiKey} onChange={(e) => change(setApiKey, e.target.value)}
        />
        <p className={hintClass}>
          {hasSavedKey && apiKey === '' ? 'Already saved — leave blank to reuse it.' : 'Ask Agouti’s support for an API key.'}
        </p>
      </div>
      <div className="flex justify-end mb-4">
        <button
          type="button" disabled={!canConnect} onClick={connect}
          className="px-4 py-2 text-sm rounded border border-zinc-400 dark:border-zinc-500 text-zinc-700 dark:text-zinc-200 hover:border-blue-500 disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {connecting ? 'Connecting…' : 'Connect'}
        </button>
      </div>
      {error && <p className="text-sm text-red-600 dark:text-red-400 mb-4">{error}</p>}

      {projects && (
        <div>
          <label className={labelClass} htmlFor="agouti-project">Project</label>
          <select id="agouti-project" className={inputClass} value={projectId} onChange={(e) => setProjectId(e.target.value)} disabled={projects.length === 0}>
            <option value="">{projects.length === 0 ? 'No projects found' : 'Select a project…'}</option>
            {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <p className={hintClass}>
            The whole project is exported: Agouti’s exports cannot be limited to one deployment. Preparing one may take
            minutes or hours; if you close the app, the same export is picked up when you resume.
          </p>
        </div>
      )}
    </div>
  )
}
