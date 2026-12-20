import { useState } from 'react'
import { api } from '../api'
import Notice from './Notice'
import type { BackupContents, BackupKind, MissingFolder, Restoration } from '../types'

const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'
const btnPrimary = 'px-4 py-2 text-sm bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors disabled:opacity-40'
const hintClass = 'text-sm text-zinc-500 dark:text-zinc-400'

const KIND_NAMES: Record<BackupKind, string> = { configs: 'Configs', publications: 'Published products', reports: 'Reports' }
const KINDS = Object.keys(KIND_NAMES) as BackupKind[]

function message(e: unknown, otherwise: string): string {
  return e instanceof Error ? e.message : otherwise
}

function MissingFolders({ folders }: { folders: MissingFolder[] }) {
  if (folders.length === 0) return null
  return (
    <Notice kind="warning" role="status">
      <p>These source folders are not in this computer. Choose where they are when you publish their next version:</p>
      <ul className="m-0 pl-4">{folders.map((f) => <li key={f.path + f.title} className="break-all">{f.title}: {f.path}</li>)}</ul>
    </Notice>
  )
}

/** Makes a backup of the settings and the published products, and restores one. */
export default function BackupPanel({ onRestored }: { onRestored: () => void }) {
  const [withReports, setWithReports] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [contents, setContents] = useState<BackupContents | null>(null)
  const [replace, setReplace] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState<Restoration | null>(null)

  async function choose(chosen: File | null) {
    setFile(chosen)
    setContents(null)
    setDone(null)
    setError(null)
    setReplace(false)
    if (!chosen) return
    setBusy(true)
    try {
      setContents(await api.readBackup(chosen))
    } catch (e) {
      setError(message(e, 'The file could not be read.'))
    } finally {
      setBusy(false)
    }
  }

  async function restore() {
    if (!file) return
    if (replace && !window.confirm('Replace what is already here with what the backup holds?')) return
    setBusy(true)
    setError(null)
    try {
      setDone(await api.restoreBackup(file, replace))
      setContents(null)
      onRestored()
    } catch (e) {
      setError(message(e, 'It could not be restored.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-8">
      <section>
        <h5 className="text-base font-semibold mb-1">Make a backup</h5>
        <p className={`${hintClass} mb-3`}>
          A .zip with your configs and the list of published products. Passwords, tokens, images and unfinished sessions are never in it.
        </p>
        <label className="flex items-center gap-2 text-sm mb-3">
          <input type="checkbox" checked={withReports} onChange={(e) => setWithReports(e.target.checked)} />
          Include the reports (they name folders and files of this computer)
        </label>
        <a className={`${btnPrimary} inline-block`} href={api.backupUrl(withReports)} download>Download backup</a>
      </section>

      <section>
        <h5 className="text-base font-semibold mb-1">Restore a backup</h5>
        <p className={`${hintClass} mb-3`}>
          Choose the file to see what it holds. Your passwords, tokens and folders are kept.
        </p>
        <input type="file" accept=".zip,application/zip" aria-label="Backup file" disabled={busy}
               onChange={(e) => void choose(e.target.files?.[0] ?? null)} className="text-sm" />
        {error && <Notice kind="error" role="alert" className="mt-3">{error}</Notice>}

        {contents && (
          <div className="mt-4 space-y-3">
            <p className="text-sm">
              Made {contents.manifest.created_at ? `on ${new Date(contents.manifest.created_at).toLocaleString()}` : ''}
              {contents.manifest.app_version ? ` with version ${contents.manifest.app_version}` : ''}.
            </p>
            <ul className="m-0 list-none p-0 text-sm">
              {KINDS.map((kind) => {
                const items = contents.items.filter((i) => i.kind === kind)
                if (items.length === 0) return null
                const here = items.filter((i) => i.here).length
                return (
                  <li key={kind}>
                    <strong>{KIND_NAMES[kind]}</strong>: {items.length}, {here} already here
                    {kind !== 'reports' && <span className={hintClass}> — {items.map((i) => i.name).join(', ')}</span>}
                  </li>
                )
              })}
            </ul>
            <MissingFolders folders={contents.missing_folders} />
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} />
              Replace what is already here too
            </label>
            <button type="button" className={btnOutline} disabled={busy} onClick={() => void restore()}>
              {busy ? 'Restoring…' : 'Restore'}
            </button>
          </div>
        )}

        {done && (
          <div className="mt-4 space-y-3">
            <Notice kind="success" role="status">
              <p>Restored.</p>
              {KINDS.filter((kind) => Object.values(done.summary[kind] ?? {}).some(Boolean)).map((kind) => (
                <p key={kind}>
                  {KIND_NAMES[kind]}: {done.summary[kind]?.added ?? 0} added, {done.summary[kind]?.replaced ?? 0} replaced, {done.summary[kind]?.kept ?? 0} left as they were.
                </p>
              ))}
            </Notice>
            <MissingFolders folders={done.missing_folders} />
          </div>
        )}
      </section>
    </div>
  )
}
