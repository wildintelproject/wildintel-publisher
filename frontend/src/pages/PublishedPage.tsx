import { useEffect, useState } from 'react'
import { api } from '../api'
import { PAGE_CLASS, PageTitle } from '../components/PageBar'
import Notice from '../components/Notice'
import { TRAIL_ICONS, usePageTrail } from '../components/Trail'
import { PRODUCT_NAMES, REPO_NAMES, describeCounts, describeSource, lastVersion } from '../publications'
import type { PublicationRecord, PublicationTarget, PublishedVersion } from '../types'

const inputClass = 'px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'
const btnPrimary = 'px-4 py-2 text-sm bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors disabled:opacity-40'
const btnDanger = 'px-4 py-2 text-sm border border-red-300 dark:border-red-800 text-red-600 dark:text-red-400 rounded hover:bg-red-50 dark:hover:bg-red-950/30 transition-colors'

function message(e: unknown, otherwise: string): string {
  return e instanceof Error ? e.message : otherwise
}

function VersionLine({ version }: { version: PublishedVersion }) {
  return (
    <div className="text-sm">
      <p>
        <strong>Version {version.version ?? '(none)'}</strong>
        <span className="text-zinc-500 dark:text-zinc-400">
          {version.published_at ? ` — ${new Date(version.published_at).toLocaleString()}` : ''}
          {Object.keys(version.counts).length > 0 ? ` — ${describeCounts(version.counts)}` : ''}
        </span>
      </p>
      <ul className="m-0 flex list-none flex-wrap gap-x-4 p-0">
        {version.targets.map((target) => (
          <li key={target.repo}>
            {target.url
              ? <a className="underline underline-offset-2" href={target.url} target="_blank" rel="noopener noreferrer">{REPO_NAMES[target.repo]}</a>
              : REPO_NAMES[target.repo]}
            {(target.doi || target.pid) && <span className="ml-1 font-mono text-xs text-zinc-500 dark:text-zinc-400">{target.doi || target.pid}</span>}
          </li>
        ))}
      </ul>
    </div>
  )
}

function RecordCard({ record, onNewVersion, onForget, onRepeat }: {
  record: PublicationRecord
  onNewVersion: () => void
  onForget: () => void
  onRepeat?: () => void
}) {
  const latest = lastVersion(record)
  // For now only an AI dataset, once how it was published is known.
  const repeatable = record.product_type === 'yolo' && ['local', 'zip', 'archive'].includes(record.source?.kind ?? '') && Boolean(record.recipe?.repos?.length)
  const earlier = record.versions.slice(0, -1).reverse()
  return (
    <article aria-label={record.title} className="rounded-xl border-2 border-zinc-300 dark:border-zinc-700 p-5">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <strong>{record.title}</strong>
        <span className="text-xs text-zinc-500 dark:text-zinc-400">{PRODUCT_NAMES[record.product_type] ?? record.product_type}</span>
        {record.sandbox && (
          <span className="rounded bg-amber-100 dark:bg-amber-950 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-700 dark:text-amber-300">Sandbox</span>
        )}
      </div>
      <p className="mb-3 text-xs text-zinc-500 dark:text-zinc-400 break-all">
        {record.source ? describeSource(record.source) : 'Source not known: you will choose it for the next version.'}
      </p>
      {latest && <VersionLine version={latest} />}
      {earlier.length > 0 && (
        <details className="mt-2">
          <summary className="cursor-pointer text-sm">Earlier versions ({earlier.length})</summary>
          <div className="mt-2 space-y-2">{earlier.map((v, i) => <VersionLine key={i} version={v} />)}</div>
        </details>
      )}
      <div className="mt-4 flex items-center gap-2">
        {onRepeat && repeatable && <button type="button" className={btnPrimary} onClick={onRepeat}>Repeat</button>}
        <button type="button" className={onRepeat && repeatable ? btnOutline : btnPrimary} onClick={onNewVersion}>Publish a new version</button>
        <button type="button" className={btnDanger} onClick={onForget}>Remove from the list</button>
      </div>
    </article>
  )
}

/** Adds something published before the app kept records, by one identifier of it. */
function AddPublished({ onAdded }: { onAdded: (record: PublicationRecord) => void }) {
  const [productType, setProductType] = useState('camtrapdp')
  const [repo, setRepo] = useState<PublicationTarget['repo']>('zenodo')
  const [identifier, setIdentifier] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function add() {
    setBusy(true)
    setError(null)
    try {
      onAdded(await api.addPublished(productType, repo, identifier.trim()))
      setIdentifier('')
    } catch (e) {
      setError(message(e, 'It could not be added.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <details className="mt-8">
      <summary className="cursor-pointer text-sm font-semibold">Add something published before</summary>
      <p className="my-3 text-sm text-zinc-500 dark:text-zinc-400">
        Give one identifier of it; the other repositories are found from it. Where it was read from and what was changed then are not known.
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label className={labelClass} htmlFor="add-type">Type</label>
          <select id="add-type" className={inputClass} value={productType} onChange={(e) => setProductType(e.target.value)}>
            {Object.entries(PRODUCT_NAMES).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </div>
        <div>
          <label className={labelClass} htmlFor="add-repo">Repository</label>
          <select id="add-repo" className={inputClass} value={repo} onChange={(e) => setRepo(e.target.value as PublicationTarget['repo'])}>
            {Object.entries(REPO_NAMES).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </div>
        <div className="min-w-[16rem] flex-1">
          <label className={labelClass} htmlFor="add-identifier">DOI, address or identifier</label>
          <input id="add-identifier" className={`${inputClass} w-full`} value={identifier} onChange={(e) => setIdentifier(e.target.value)} />
        </div>
        <button type="button" className={btnOutline} disabled={busy || !identifier.trim()} onClick={add}>{busy ? 'Looking…' : 'Add'}</button>
      </div>
      {error && <p role="alert" className="mt-2 text-sm text-red-600 dark:text-red-400">{error}</p>}
    </details>
  )
}

interface Props {
  onNewVersion: (record: PublicationRecord) => void
  /** Publishes a new version the way the last one was, without the assistant. */
  onRepeat?: (record: PublicationRecord) => void
  onClose: () => void
}

export default function PublishedPage({ onNewVersion, onRepeat, onClose }: Props) {
  usePageTrail({ title: 'Published', icon: TRAIL_ICONS.published, description: 'What has been published, to publish new versions of it' })
  const [records, setRecords] = useState<PublicationRecord[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.publications().then(setRecords).catch((e) => setError(message(e, 'The list could not be read.')))
  }, [])

  async function forget(record: PublicationRecord) {
    if (!window.confirm(`Remove «${record.title}» from the list? What was published stays published.`)) return
    setError(null)
    try {
      await api.forgetPublication(record.id)
      setRecords((all) => (all ?? []).filter((r) => r.id !== record.id))
    } catch (e) {
      setError(message(e, 'It could not be removed.'))
    }
  }

  return (
    <div className={PAGE_CLASS}>
      <PageTitle title="Published products" description="Kept on this computer. A new version starts from where the last one was read and what you changed in it."
                 actions={<button type="button" className={btnOutline} onClick={onClose}>Close</button>} />
      {error && <Notice kind="error" role="alert" className="mb-4">{error}</Notice>}
      {records?.length === 0 && (
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Nothing yet. What you publish from now on appears here; dry runs do not.</p>
      )}
      <div className="space-y-4">
        {records?.map((record) => (
          <RecordCard key={record.id} record={record} onNewVersion={() => onNewVersion(record)} onForget={() => void forget(record)} onRepeat={onRepeat && (() => onRepeat(record))} />
        ))}
      </div>
      <AddPublished onAdded={(record) => setRecords((all) => [record, ...(all ?? [])])} />
    </div>
  )
}
