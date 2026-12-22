import { useEffect, useState } from 'react'
import { api } from '../api'
import type { S3ArchiveResult } from '../api'
import type { S3Remote } from '../types'

const inputClass = 'w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const btnOutline = 'px-3 py-2 text-sm border border-zinc-400 dark:border-zinc-500 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2 whitespace-nowrap'
const btnPrimary = 'px-3 py-2 text-sm bg-emerald-600 text-white rounded hover:bg-emerald-500 transition-colors disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2 whitespace-nowrap'

interface Props {
  /** The folder of the package, already prepared (its images hosted: every public filePath must be a public address). */
  inputDir: string
  /** The whole publication is a simulation: the archive is only checked, never uploaded. */
  dryRun?: boolean
  /** Called with the address GBIF is to read, once the archive is hosted (or would be, in a simulation); null if it is undone. */
  onHosted: (url: string | null) => void
}

type Status = { state: 'idle' | 'working' | 'error'; message: string }

/** Offers to host the camtrapdp-remote.zip that GBIF reads in an S3 bucket of the user's own, in a saved remote that holds
 * archives (Settings → S3), instead of leaving it wherever another repository puts it. The address of a version does not change
 * and a version is never overwritten, which is what GBIF needs from the address it registers. */
export default function ArchiveHostingPicker({ inputDir, dryRun = false, onHosted }: Props) {
  const [remotes, setRemotes] = useState<S3Remote[] | null>(null)
  const [remoteId, setRemoteId] = useState('')
  const [status, setStatus] = useState<Status>({ state: 'idle', message: '' })
  const [checked, setChecked] = useState<S3ArchiveResult | null>(null)
  const [hosted, setHosted] = useState<S3ArchiveResult | null>(null)

  useEffect(() => {
    Promise.resolve().then(() => api.s3GetConfig()).then(({ remotes: all }) => {
      // The bucket of the images is never the one of the archives.
      const archives = all.filter((r) => r.kind === 'archives')
      setRemotes(archives)
      if (archives.length === 1) setRemoteId(archives[0].id)
    }).catch(() => setRemotes([]))
  }, [])

  // `dry`: build and check, upload nothing. `adopt`: take the address it gives as the one GBIF is to read.
  async function run(dry: boolean, adopt: boolean) {
    setStatus({ state: 'working', message: '' })
    setChecked(null)
    try {
      const result = await api.s3PublishArchive(inputDir, remoteId, dry)
      setStatus({ state: 'idle', message: '' })
      if (!adopt) {
        setChecked(result)
        return
      }
      setHosted(result)
      onHosted(result.url)
    } catch (e) {
      setStatus({ state: 'error', message: e instanceof Error ? e.message : 'Could not host the archive.' })
    }
  }

  function undo() {
    setHosted(null)
    setChecked(null)
    onHosted(null)
  }

  if (remotes === null) return null
  if (remotes.length === 0) {
    return (
      <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-4">
        To host the archive in a bucket of your own, add an S3 remote that holds <em>archives</em> under Settings → S3 (a different
        bucket from the one of the images).
      </p>
    )
  }

  const working = status.state === 'working'
  return (
    <div className="mb-5 p-4 rounded-lg border border-zinc-200 dark:border-zinc-700" data-testid="archive-hosting">
      <h5 className="text-sm font-semibold mb-1 text-zinc-800 dark:text-zinc-200">Host the archive in your own bucket</h5>
      <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-3">
        The zip GBIF reads is built from this package and uploaded under its dataset name and version. That address does not
        change, and a version is never overwritten. The images must already be hosted: every public file path has to be a public
        address, or nothing is uploaded.
      </p>

      {hosted ? (
        <div>
          <p className="text-sm text-emerald-600 dark:text-emerald-400 break-all">
            {dryRun ? 'Would be hosted at ' : 'Hosted at '}<span className="font-mono">{hosted.url}</span>
          </p>
          <button type="button" className={btnOutline + ' mt-2'} onClick={undo}>Choose another address</button>
        </div>
      ) : (
        <>
          <label className={labelClass} htmlFor="archive-remote">Remote</label>
          <select id="archive-remote" className={inputClass} value={remoteId} onChange={(e) => { setRemoteId(e.target.value); setChecked(null) }}>
            <option value="">Choose a remote…</option>
            {remotes.map((r) => <option key={r.id} value={r.id}>{r.name}{r.bucket ? ` — ${r.bucket}` : ''}</option>)}
          </select>
          <div className="flex justify-end gap-2 mt-3">
            <button type="button" className={btnOutline} disabled={!remoteId || working} onClick={() => run(true, false)}>
              Check
            </button>
            <button type="button" className={btnPrimary} disabled={!remoteId || working} onClick={() => run(dryRun, true)}>
              {working ? 'Working…' : dryRun ? 'Use this address' : 'Host the archive'}
            </button>
          </div>
          {checked && (
            <div className="mt-2 text-sm">
              <p className={checked.already_there ? 'text-amber-600 dark:text-amber-400' : 'text-emerald-600 dark:text-emerald-400'}>
                {checked.already_there
                  ? `${checked.name} ${checked.version} is already there: raise the version of datapackage.json to host another.`
                  : `Ready: ${checked.name} ${checked.version} would be uploaded.`}
              </p>
              <p className="font-mono text-xs break-all text-zinc-500 dark:text-zinc-400">{checked.url}</p>
              {checked.warnings.map((w) => <p key={w} className="text-xs text-amber-600 dark:text-amber-400 mt-1">⚠ {w}</p>)}
            </div>
          )}
          {status.state === 'error' && (
            <p className="text-sm text-red-600 dark:text-red-400 mt-2 whitespace-pre-line">{status.message}</p>
          )}
        </>
      )}
    </div>
  )
}
