import { GALLERY_LICENSES, type GalleryForm } from '../galleryCard'
import type { ProductAuthor } from '../types'
import { isNewerVersion } from '../versions'
import Notice from './Notice'

const inputClass = 'w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1'
const linkClass = 'text-sm text-blue-600 dark:text-blue-400 hover:underline'
const required = <span className="font-normal text-zinc-500"> · Required</span>

interface Props {
  value: GalleryForm
  onChange: (value: GalleryForm) => void
  images: { count: number; size: number; with_gps: number }
  previousVersion: string | null
}

function size(bytes: number) {
  return bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1e3))} KB`
}

/** The small editor of gallery.yaml. */
export default function GalleryCardEditor({ value, onChange, images, previousVersion }: Props) {
  const set = (key: 'title' | 'description' | 'version' | 'license', text: string) => onChange({ ...value, [key]: text })
  const setAuthor = (index: number, key: keyof ProductAuthor, text: string) =>
    onChange({ ...value, authors: value.authors.map((a, i) => (i === index ? { ...a, [key]: text } : a)) })

  return (
    <div className="space-y-5">
      <Notice kind="info">Your changes are saved to a working copy. The original folder is never changed.</Notice>
      <p className="text-sm text-zinc-700 dark:text-zinc-300">
        {images.count.toLocaleString('en-US')} {images.count === 1 ? 'image' : 'images'} · {size(images.size)}
      </p>
      {images.with_gps > 0 && (
        <Notice kind="warning" role="status">
          {images.with_gps.toLocaleString('en-US')} {images.with_gps === 1 ? 'image says' : 'images say'} where it was taken (GPS in its EXIF), and is published
          as it is. Remove the positions first if they must not be public, for instance with sensitive species.
        </Notice>
      )}

      <div>
        <label htmlFor="gallery-title" className={labelClass}>Title{required}</label>
        <input id="gallery-title" aria-required className={inputClass} value={value.title} onChange={(e) => set('title', e.target.value)} />
      </div>
      <div>
        <label htmlFor="gallery-description" className={labelClass}>Description{required}</label>
        <textarea id="gallery-description" aria-required rows={3} className={inputClass} value={value.description} onChange={(e) => set('description', e.target.value)} />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label htmlFor="gallery-version" className={labelClass}>Version{required}</label>
          <input id="gallery-version" aria-required placeholder="1.0" className={inputClass} value={value.version} onChange={(e) => set('version', e.target.value)} />
          {!isNewerVersion(value.version, previousVersion) && <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">It must be newer than {previousVersion}.</p>}
        </div>
        <div>
          <label htmlFor="gallery-license" className={labelClass}>License{required}</label>
          <input id="gallery-license" aria-required list="gallery-licenses" className={inputClass} value={value.license} onChange={(e) => set('license', e.target.value)} />
          <p className={hintClass}>An SPDX identifier.</p>
          <datalist id="gallery-licenses">{GALLERY_LICENSES.map((id) => <option key={id} value={id} />)}</datalist>
        </div>
      </div>

      <div>
        <p className={labelClass}>Authors{required}</p>
        <div className="space-y-2">
          {value.authors.map((author, i) => (
            <div key={i} className="grid grid-cols-[1fr_1fr_1fr_auto] gap-2 items-center">
              <input aria-label={`Name of author ${i + 1}`} placeholder="Name" className={inputClass} value={author.name ?? ''} onChange={(e) => setAuthor(i, 'name', e.target.value)} />
              <input aria-label={`Affiliation of author ${i + 1}`} placeholder="Affiliation" className={inputClass} value={author.affiliation ?? ''} onChange={(e) => setAuthor(i, 'affiliation', e.target.value)} />
              <input aria-label={`ORCID of author ${i + 1}`} placeholder="ORCID (optional)" className={`${inputClass} font-mono`} value={author.orcid ?? ''} onChange={(e) => setAuthor(i, 'orcid', e.target.value)} />
              <button type="button" className={linkClass} disabled={value.authors.length === 1} onClick={() => onChange({ ...value, authors: value.authors.filter((_, j) => j !== i) })}>Remove</button>
            </div>
          ))}
        </div>
        <button type="button" className={`${linkClass} mt-2`} onClick={() => onChange({ ...value, authors: [...value.authors, { name: '', affiliation: '', orcid: '' }] })}>+ Add an author</button>
      </div>
    </div>
  )
}
