import { useMemo, useRef, useState } from 'react'
import { DEFAULT_COLUMNS, matchRows, missingOf, rowsOfCsv, type CatalogRow, type KnownColumns } from '../galleryCatalog'

const inputClass = 'w-full px-2 py-1.5 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const btnOutline = 'px-3 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-40'
const btnPrimary = 'px-5 py-2 text-sm bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed'
const PAGE = 25

interface Props {
  known: KnownColumns
  images: string[]
  byImage: Record<string, CatalogRow>
  orphans: CatalogRow[]
  dirty: boolean
  saving: boolean
  error: string | null
  csv: string
  onChange: (byImage: Record<string, CatalogRow>, orphans: CatalogRow[]) => void
  onSave: () => void
}

/** A table with a row per image and the columns of catalog.csv: edit, import and export it. */
export default function GalleryCatalogEditor({ known, images, byImage, orphans, dirty, saving, error, csv, onChange, onSave }: Props) {
  const used = useMemo(() => Object.keys(known).filter((name) => name !== 'filename' && Object.values(byImage).some((row) => row[name])), [known, byImage])
  const [shown, setShown] = useState<string[]>(() => [...new Set([...DEFAULT_COLUMNS, ...used])])
  const [page, setPage] = useState(0)
  const [filter, setFilter] = useState('')
  const [importError, setImportError] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  const columns = Object.keys(known).filter((name) => name !== 'filename' && shown.includes(name))
  const visible = images.filter((path) => path.toLowerCase().includes(filter.trim().toLowerCase()))
  const pages = Math.max(1, Math.ceil(visible.length / PAGE))
  const current = Math.min(page, pages - 1)
  const rows = visible.slice(current * PAGE, current * PAGE + PAGE)
  const lacking = images.filter((path) => missingOf(byImage[path], shown).length > 0).length

  const set = (path: string, name: string, value: string) => onChange({ ...byImage, [path]: { ...(byImage[path] ?? { filename: path }), [name]: value } }, orphans)

  const importFile = async (file: File) => {
    setImportError(null)
    const result = rowsOfCsv(await file.text(), known)
    if ('error' in result) { setImportError(result.error); return }
    const matched = matchRows(result.rows, images)
    onChange(matched.byImage, matched.orphans)
    setShown((now) => [...new Set([...now, ...Object.keys(known).filter((name) => result.rows.some((row) => row[name]))])])
  }

  const download = () => {
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'catalog.csv'
    link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-zinc-600 dark:text-zinc-400">
        One row per image. What you leave empty is described by what the image says of itself. It is saved in the working copy: the
        folder is never changed.
      </p>

      <fieldset>
        <legend className="text-sm font-semibold text-zinc-700 dark:text-zinc-300 mb-1.5">Columns shown</legend>
        <div className="flex flex-wrap gap-x-4 gap-y-1">
          {Object.entries(known).filter(([name]) => name !== 'filename').map(([name, what]) => (
            <label key={name} title={what} className="flex items-center gap-1.5 text-sm text-zinc-800 dark:text-zinc-200">
              <input type="checkbox" checked={shown.includes(name)} onChange={(e) => setShown(e.target.checked ? [...shown, name] : shown.filter((n) => n !== name))} />
              <span className="font-mono text-xs">{name}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="flex flex-wrap items-center gap-3">
        <input aria-label="Filter the images by name" placeholder="Filter by name" className={`${inputClass} max-w-xs`} value={filter} onChange={(e) => { setFilter(e.target.value); setPage(0) }} />
        <button type="button" className={btnOutline} onClick={() => fileInput.current?.click()}>Import a CSV</button>
        <input ref={fileInput} type="file" accept=".csv,text/csv" aria-label="Import a catalog.csv" className="hidden" onChange={(e) => { const file = e.target.files?.[0]; if (file) void importFile(file); e.target.value = '' }} />
        <button type="button" className={btnOutline} disabled={!csv} onClick={download}>Export the CSV</button>
        <span className="text-sm text-zinc-600 dark:text-zinc-400">
          {images.length.toLocaleString('en-US')} {images.length === 1 ? 'image' : 'images'}{lacking > 0 && ` · ${lacking.toLocaleString('en-US')} still lack alt text or a creator`}
        </span>
      </div>
      {importError && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{importError}</p>}

      {orphans.length > 0 && (
        <div role="status" className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-800 dark:text-amber-300">
          <p>{orphans.length} {orphans.length === 1 ? 'row matches' : 'rows match'} no image: {orphans.slice(0, 5).map((row) => row.filename).join(', ')}{orphans.length > 5 ? ' …' : ''}.</p>
          <button type="button" className="mt-1 underline" onClick={() => onChange(byImage, [])}>Remove {orphans.length === 1 ? 'it' : 'them'}</button>
        </div>
      )}

      <div className="overflow-x-auto rounded-lg border border-zinc-200 dark:border-zinc-700">
        <table className="w-full text-sm">
          <thead className="bg-zinc-50 dark:bg-zinc-800/60 text-left text-xs text-zinc-600 dark:text-zinc-400">
            <tr>
              <th scope="col" className="px-2 py-2 font-semibold">Image</th>
              {columns.map((name) => <th key={name} scope="col" className="px-2 py-2 font-mono font-semibold">{name}</th>)}
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-200 dark:divide-zinc-700">
            {rows.map((path) => {
              const missing = missingOf(byImage[path], shown)
              return (
                <tr key={path}>
                  <th scope="row" className="px-2 py-1.5 text-left font-mono text-xs font-normal break-all max-w-[16rem]">
                    {path}
                    {missing.length > 0 && <span className="ml-2 text-amber-600 dark:text-amber-400">lacks {missing.join(', ')}</span>}
                  </th>
                  {columns.map((name) => (
                    <td key={name} className="px-1 py-1 min-w-[9rem]">
                      <input aria-label={`${name} of ${path}`} className={inputClass} value={byImage[path]?.[name] ?? ''} onChange={(e) => set(path, name, e.target.value)} />
                    </td>
                  ))}
                </tr>
              )
            })}
            {rows.length === 0 && <tr><td className="px-2 py-3 text-zinc-500" colSpan={columns.length + 1}>No image matches the filter.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="flex items-center gap-3">
        <button type="button" className={btnOutline} disabled={current === 0} onClick={() => setPage(current - 1)}>Previous</button>
        <span className="text-sm text-zinc-600 dark:text-zinc-400">Page {current + 1} of {pages}</span>
        <button type="button" className={btnOutline} disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>Next page</button>
      </div>

      <div className="flex items-center gap-3 pt-2">
        <button type="button" className={btnPrimary} disabled={!dirty || saving} onClick={onSave}>{saving ? 'Saving…' : 'Save the catalog'}</button>
        {dirty ? <span role="status" className="text-sm text-amber-600 dark:text-amber-400">Not saved yet: save it to be able to continue.</span>
          : <span className="text-sm text-zinc-500">Saved.</span>}
      </div>
      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
    </div>
  )
}
