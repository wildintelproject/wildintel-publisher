import { useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import {
  COORDINATE_POLICIES, DEFAULT_COORDINATE_DECIMALS, GALLERY_LICENSES, GALLERY_SECTIONS, gallerySectionFilled, thumbnailSizeIsValid, type GalleryForm,
} from '../galleryCard'
import { api } from '../api'
import { csvOfRows, matchRows, rowsToSave, type CatalogRow, type KnownColumns } from '../galleryCatalog'
import { CONTRIBUTOR_TYPES, RELATION_TYPES, RESOURCE_TYPES } from '../softwareMetadata'
import type { ProductAuthor } from '../types'
import { isNewerVersion } from '../versions'
import { tabId, tabPanelClass } from '../sectionTabs'
import { authorIsBlank, authorIsInvalid, authorIsNotSplit } from '../yoloMetadata'
import Notice, { StatusIcon } from './Notice'
import GalleryCatalogEditor from './GalleryCatalogEditor'
import SectionTabs from './SectionTabs'
import { YoloGrantsEditor, YoloLanguageField } from './YoloDocumentationEditor'

const inputClass = 'w-full px-3 py-2.5 text-sm rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const invalidInputClass = 'w-full px-3 py-2.5 text-sm rounded-lg border border-red-500 dark:border-red-500 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1'
const linkClass = 'text-sm text-blue-600 dark:text-blue-400 hover:underline'
const groupTitle = 'text-base font-semibold text-zinc-900 dark:text-zinc-100'
const groupClass = 'space-y-4 pt-6 mt-6 border-t border-zinc-200 dark:border-zinc-700'
const btnOutline = 'px-3 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors'
const required = <span className="font-normal text-zinc-500"> · Required</span>

type TextKey = 'title' | 'description' | 'version' | 'license' | 'keywords' | 'credit' | 'contactName' | 'contactEmail' | 'area' | 'method'
  | 'periodStart' | 'periodEnd' | 'protocol' | 'devices' | 'selection' | 'processing' | 'privacyNotes' | 'ethics' | 'coordinateDecimals' | 'thumbnailSize'

interface Props {
  value: GalleryForm
  onChange: (value: GalleryForm) => void
  images: { count: number; size: number; with_gps: number }
  previousVersion: string | null
  /** The working copy: with it the catalog.csv is edited too, in its own tab. */
  inputDir?: string
  /** Told whenever the catalog has changes that are not saved. */
  onCatalogDirty?: (dirty: boolean) => void
}

interface CatalogState {
  known: KnownColumns
  images: string[]
  byImage: Record<string, CatalogRow>
  orphans: CatalogRow[]
  /** The CSV as it is on disk. */
  saved: string
}

function size(bytes: number) {
  return bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1e3))} KB`
}

/** The editor of gallery.yaml, in sections like the other products. What it writes goes to the working copy. */
export default function GalleryCardEditor({ value, onChange, images, previousVersion, inputDir, onCatalogDirty }: Props) {
  const [section, setSection] = useState(0)
  const [catalog, setCatalog] = useState<CatalogState | null>(null)
  const [catalogError, setCatalogError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const csvNow = useMemo(
    () => (catalog ? csvOfRows(rowsToSave(catalog.byImage, catalog.orphans, catalog.images), catalog.known) : ''),
    [catalog],
  )
  const dirty = catalog !== null && csvNow !== catalog.saved

  useEffect(() => { onCatalogDirty?.(dirty) }, [dirty, onCatalogDirty])

  useEffect(() => {
    if (!inputDir) return
    let current = true
    setCatalog(null)
    setCatalogError(null)
    Promise.resolve().then(() => api.galleryCatalog(inputDir)).then((answer) => {
      if (!current) return
      const matched = matchRows(answer.rows as CatalogRow[], answer.images)
      setCatalog({ known: answer.known, images: answer.images, byImage: matched.byImage, orphans: matched.orphans, saved: csvOfRows(answer.rows as CatalogRow[], answer.known) })
    }).catch((error) => { if (current) setCatalogError(error instanceof Error ? error.message : 'The catalog could not be read.') })
    return () => { current = false }
  }, [inputDir])

  const saveCatalog = async () => {
    if (!inputDir || !catalog) return
    setSaving(true)
    setSaveError(null)
    try {
      await api.updateGalleryCatalog(inputDir, rowsToSave(catalog.byImage, catalog.orphans, catalog.images))
      setCatalog({ ...catalog, saved: csvNow })
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : 'The catalog could not be saved.')
    } finally {
      setSaving(false)
    }
  }

  const set = (key: TextKey, text: string) => onChange({ ...value, [key]: text })
  const setAuthor = (index: number, key: keyof ProductAuthor, text: string) =>
    onChange({ ...value, authors: value.authors.map((a, i) => (i === index ? { ...a, [key]: text } : a)) })
  const setContributor = (index: number, key: 'name' | 'type' | 'affiliation', text: string) =>
    onChange({ ...value, contributors: value.contributors.map((c, i) => (i === index ? { ...c, [key]: text } : c)) as GalleryForm['contributors'] })
  const setWork = (index: number, key: 'identifier' | 'relation' | 'resource_type', text: string) =>
    onChange({ ...value, related_works: value.related_works.map((w, i) => (i === index ? { ...w, [key]: text } : w)) as GalleryForm['related_works'] })
  const setPublication = (index: number, key: 'citation' | 'doi', text: string) =>
    onChange({ ...value, related_publications: value.related_publications.map((p, i) => (i === index ? { ...p, [key]: text } : p)) })

  const field = (key: TextKey, label: string, options: { rows?: number; hint?: string; placeholder?: string; mono?: boolean; required?: boolean } = {}) => {
    const id = `gallery-${key}`
    const common = { id, value: value[key], placeholder: options.placeholder, className: `${inputClass} ${options.mono ? 'font-mono' : ''}`, 'aria-required': options.required }
    return (
      <div>
        <label htmlFor={id} className={labelClass}>{label}{options.required && required}</label>
        {options.rows
          ? <textarea {...common} rows={options.rows} onChange={(e) => set(key, e.target.value)} />
          : <input {...common} type="text" onChange={(e) => set(key, e.target.value)} />}
        {options.hint && <p className={hintClass}>{options.hint}</p>}
      </div>
    )
  }
  const grid = (children: ReactNode) => <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">{children}</div>
  const group = (title: string, children: ReactNode, hint?: string) => (
    <div className={groupClass}>
      <h6 className={groupTitle}>{title}</h6>
      {hint && <p className={`${hintClass} -mt-2`}>{hint}</p>}
      {children}
    </div>
  )

  const requiredReady = [value.title, value.description, value.version, value.license].every((v) => v.trim()) && isNewerVersion(value.version, previousVersion)
  const authorsReady = value.authors.some((a) => !authorIsBlank(a)) && !value.authors.some(authorIsInvalid)
  const tick = <span role="img" aria-label="Complete" className="text-emerald-500"><StatusIcon kind="success" className="h-5 w-5" /></span>
  const pending = <span className="text-xs px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-400">Required</span>
  const status = (index: number): ReactNode => {
    if (index === 0) return requiredReady ? tick : pending
    if (index === 1) return authorsReady ? tick : pending
    if (index === 4) {
      if (dirty) return <span className="text-xs px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-400">Not saved</span>
      const described = catalog ? Object.values(catalog.byImage).filter((row) => Object.keys(row).some((k) => k !== 'filename' && row[k]?.trim())).length : 0
      return <span className="text-xs px-2.5 py-1 rounded-full bg-zinc-100 dark:bg-zinc-800 text-zinc-500 dark:text-zinc-400">{described > 0 ? `${described} described` : 'Optional'}</span>
    }
    const count = gallerySectionFilled(value, index)
    return <span className="text-xs px-2.5 py-1 rounded-full bg-zinc-100 dark:bg-zinc-800 text-zinc-500 dark:text-zinc-400">{count > 0 ? `${count} filled` : 'Optional'}</span>
  }

  const contentRef = useRef<HTMLDivElement>(null)
  const firstRender = useRef(true)
  // The cursor goes to the first field of the section chosen, and the field is centred on the screen.
  useEffect(() => {
    if (firstRender.current) { firstRender.current = false; return }
    const first = contentRef.current?.querySelector<HTMLElement>('input:not([type="hidden"]):not([disabled]), textarea:not([disabled]), select:not([disabled])')
    if (!first) return
    first.focus({ preventScroll: true })
    first.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
  }, [section])

  return (
    <div className="space-y-5">
      <Notice kind="info">Your changes are saved to a working copy. The original folder is never changed.</Notice>
      <p className="text-sm text-zinc-700 dark:text-zinc-300">
        {images.count.toLocaleString('en-US')} {images.count === 1 ? 'image' : 'images'} · {size(images.size)}
      </p>
      {images.with_gps > 0 && (
        <Notice kind="warning" role="status">
          {images.with_gps.toLocaleString('en-US')} {images.with_gps === 1 ? 'image says' : 'images say'} where it was taken (GPS in its EXIF), and is published
          as it is{value.stripGps ? ', unless the positions are removed, as asked in Method & Privacy' : '. Remove the positions first if they must not be public, for instance with sensitive species, or ask for it in Method & Privacy'}.
        </Notice>
      )}

      <div>
        <SectionTabs
          ariaLabel="Sections of the gallery" section={section} onChange={setSection}
          tabs={GALLERY_SECTIONS.filter((item) => item.id !== 'catalog' || inputDir).map((item) => ({ id: item.id, title: item.title, status: status(GALLERY_SECTIONS.indexOf(item)) }))}
        />
        <div
          key={section} ref={contentRef} id="section-tab-panel" role="tabpanel" aria-labelledby={tabId(GALLERY_SECTIONS[section].id)}
          className={`section-enter space-y-5 ${tabPanelClass}`}
        >
          {section === 0 && (
            <div className="space-y-5">
              {field('title', 'Title', { required: true })}
              {field('description', 'Description', { required: true, rows: 3 })}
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
              <YoloLanguageField value={value} onChange={onChange} />
              {field('keywords', 'Keywords', { hint: 'Separated by commas. They are how the record is found.', placeholder: 'camera trap, wildlife' })}
              {field('credit', 'Credit', { hint: 'How the images are to be credited.' })}
            </div>
          )}

          {section === 1 && (
            <div className="space-y-5">
              <div>
                <p className={labelClass}>Authors{required}</p>
                <div className="space-y-2">
                  {value.authors.map((author, i) => (
                    <div key={i} className="space-y-2">
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <input aria-label={`Author ${i + 1} given names`} placeholder="Given names" aria-invalid={authorIsInvalid(author)} className={authorIsInvalid(author) ? invalidInputClass : inputClass} value={author.given_names ?? ''} onChange={(e) => setAuthor(i, 'given_names', e.target.value)} />
                        <input aria-label={`Author ${i + 1} family names`} placeholder="Family names" aria-invalid={authorIsInvalid(author)} className={authorIsInvalid(author) ? invalidInputClass : inputClass} value={author.family_names ?? ''} onChange={(e) => setAuthor(i, 'family_names', e.target.value)} />
                      </div>
                      {authorIsNotSplit(author) && (
                        <p className={hintClass}>Saved as “{author.name}”. Fill in both fields so the repositories and the citation can tell the given names from the family names.</p>
                      )}
                      <div className="grid grid-cols-1 sm:grid-cols-[1fr_1fr_1fr_auto] gap-2 items-center">
                        <input aria-label={`Affiliation of author ${i + 1}`} placeholder="Affiliation" className={inputClass} value={author.affiliation ?? ''} onChange={(e) => setAuthor(i, 'affiliation', e.target.value)} />
                        <input aria-label={`ORCID of author ${i + 1}`} placeholder="ORCID (optional)" className={`${inputClass} font-mono`} value={author.orcid ?? ''} onChange={(e) => setAuthor(i, 'orcid', e.target.value)} />
                        <input aria-label={`ROR of the affiliation of author ${i + 1}`} placeholder="ROR (optional)" className={`${inputClass} font-mono`} value={author.ror ?? ''} onChange={(e) => setAuthor(i, 'ror', e.target.value)} />
                        <button type="button" className={linkClass} disabled={value.authors.length === 1} onClick={() => onChange({ ...value, authors: value.authors.filter((_, j) => j !== i) })}>Remove</button>
                      </div>
                    </div>
                  ))}
                </div>
                {value.authors.some(authorIsInvalid) && (
                <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">Every author needs both its given names and its family names.</p>
              )}
              <button type="button" className={`${linkClass} mt-2`} onClick={() => onChange({ ...value, authors: [...value.authors, { name: '', given_names: '', family_names: '', affiliation: '', orcid: '', ror: '' }] })}>+ Add an author</button>
              </div>
              {group('Contact', grid(<>
                {field('contactName', 'Contact name', { hint: 'Who answers about the images.' })}
                {field('contactEmail', 'Contact email', { hint: 'Public: the records leave it out, but the gallery.yaml that is published keeps it.' })}
              </>))}
              {group('Other contributors', (
                <div>
                  {value.contributors.map((c, i) => (
                    <div key={i} className="grid grid-cols-1 sm:grid-cols-[1fr_12rem_1fr_auto] gap-2 mb-2 items-center">
                      <input aria-label={`Name of contributor ${i + 1}`} placeholder="Name" className={inputClass} value={c.name} onChange={(e) => setContributor(i, 'name', e.target.value)} />
                      <select aria-label={`Role of contributor ${i + 1}`} className={inputClass} value={c.type} onChange={(e) => setContributor(i, 'type', e.target.value)}>
                        {CONTRIBUTOR_TYPES.map((type) => <option key={type} value={type}>{type}</option>)}
                      </select>
                      <input aria-label={`Affiliation of contributor ${i + 1}`} placeholder="Affiliation (optional)" className={inputClass} value={c.affiliation ?? ''} onChange={(e) => setContributor(i, 'affiliation', e.target.value)} />
                      <button type="button" className={btnOutline} aria-label={`Remove contributor ${i + 1}`} onClick={() => onChange({ ...value, contributors: value.contributors.filter((_, j) => j !== i) })}>✕</button>
                    </div>
                  ))}
                  <button type="button" className={btnOutline} onClick={() => onChange({ ...value, contributors: [...value.contributors, { name: '', type: 'ProjectLeader', affiliation: '' }] })}>+ Add a contributor</button>
                </div>
              ), 'Anyone else, with the role of the DataCite schema: a project leader, a rights holder…')}
            </div>
          )}

          {section === 2 && (
            <div className="space-y-5">
              <YoloGrantsEditor value={value} onChange={onChange} />
              {group('Related publications', (
                <div>
                  {value.related_publications.map((p, i) => (
                    <div key={i} className="flex gap-2 mb-2">
                      <input aria-label={`Citation of publication ${i + 1}`} className={inputClass} placeholder="Citation" value={p.citation} onChange={(e) => setPublication(i, 'citation', e.target.value)} />
                      <input aria-label={`DOI of publication ${i + 1}`} className={`${inputClass} max-w-[14rem]`} placeholder="DOI" value={p.doi ?? ''} onChange={(e) => setPublication(i, 'doi', e.target.value)} />
                      <button type="button" className={btnOutline} aria-label={`Remove publication ${i + 1}`} onClick={() => onChange({ ...value, related_publications: value.related_publications.filter((_, j) => j !== i) })}>✕</button>
                    </div>
                  ))}
                  <button type="button" className={btnOutline} onClick={() => onChange({ ...value, related_publications: [...value.related_publications, { citation: '', doi: '' }] })}>+ Add publication</button>
                </div>
              ))}
              {group('Related works', (
                <div>
                  {value.related_works.map((w, i) => (
                    <div key={i} className="grid grid-cols-1 sm:grid-cols-[1fr_11rem_9rem_auto] gap-2 mb-2 items-center">
                      <input aria-label={`DOI or address of related work ${i + 1}`} placeholder="DOI or address" className={`${inputClass} font-mono`} value={w.identifier} onChange={(e) => setWork(i, 'identifier', e.target.value)} />
                      <select aria-label={`Relation of related work ${i + 1}`} className={inputClass} value={w.relation} onChange={(e) => setWork(i, 'relation', e.target.value)}>
                        {RELATION_TYPES.map((relation) => <option key={relation} value={relation}>{relation}</option>)}
                      </select>
                      <select aria-label={`Kind of related work ${i + 1}`} className={inputClass} value={w.resource_type} onChange={(e) => setWork(i, 'resource_type', e.target.value)}>
                        {RESOURCE_TYPES.map((kind) => <option key={kind} value={kind}>{kind}</option>)}
                      </select>
                      <button type="button" className={btnOutline} aria-label={`Remove related work ${i + 1}`} onClick={() => onChange({ ...value, related_works: value.related_works.filter((_, j) => j !== i) })}>✕</button>
                    </div>
                  ))}
                  <button type="button" className={btnOutline} onClick={() => onChange({ ...value, related_works: [...value.related_works, { identifier: '', relation: 'isDerivedFrom', resource_type: 'dataset' }] })}>+ Add a related work</button>
                </div>
              ), 'The dataset the photographs come from, a web gallery, or the paper that uses them.')}
            </div>
          )}

          {section === 3 && (
            <div className="space-y-5">
              {group('How the images were obtained', (
                <div className="space-y-4">
                  {grid(<>
                    {field('area', 'Area', { placeholder: 'Doñana National Park' })}
                    {field('method', 'Method', { placeholder: 'camera traps' })}
                    {field('periodStart', 'From', { placeholder: '2024-03-01', hint: 'A date, ISO 8601.' })}
                    {field('periodEnd', 'To', { placeholder: '2024-09-30' })}
                  </>)}
                  {field('protocol', 'Protocol')}
                  {field('devices', 'Devices', { rows: 2, hint: 'One per line.' })}
                </div>
              ), 'Written to methodology.md, only if given.')}
              {group('Selection and processing', (
                <div className="space-y-4">
                  {field('selection', 'How the images were chosen', { rows: 2 })}
                  {field('processing', 'What was done to them', { rows: 2, hint: 'Cropping, resizing, blurring…' })}
                </div>
              ))}
              {group('Thumbnails', (
                <div>
                  {field('thumbnailSize', 'Longest side, in pixels', { placeholder: '256', hint: 'Empty for none. A small JPEG of each image goes under thumbnails/, without its EXIF data. Between 32 and 1024.' })}
                  {!thumbnailSizeIsValid(value.thumbnailSize) && <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">A whole number between 32 and 1024, or empty.</p>}
                </div>
              ), 'So that a viewer need not download the images to see them.')}
              {group('Privacy', (
                <div className="space-y-4">
                  {grid(<>
                    <div>
                      <label htmlFor="gallery-coordinates" className={labelClass}>Coordinates in the catalog</label>
                      <select id="gallery-coordinates" className={inputClass} value={value.coordinates} onChange={(e) => onChange({ ...value, coordinates: e.target.value as GalleryForm['coordinates'] })}>
                        <option value="">Not said</option>
                        {COORDINATE_POLICIES.map((policy) => <option key={policy} value={policy}>{policy}</option>)}
                      </select>
                      <p className={hintClass}>generalized rounds them, omitted leaves them out of the published catalog.</p>
                    </div>
                    {value.coordinates === 'generalized' && field('coordinateDecimals', 'Decimals kept', { placeholder: String(DEFAULT_COORDINATE_DECIMALS), hint: 'Two decimals is about a kilometre.' })}
                  </>)}
                  <label className="flex items-center gap-2 text-sm text-zinc-800 dark:text-zinc-200">
                    <input type="checkbox" checked={value.stripGps} onChange={(e) => onChange({ ...value, stripGps: e.target.checked })} />
                    Remove the GPS position from the EXIF of the published images
                  </label>
                  {field('privacyNotes', 'Notes', { rows: 2 })}
                  {field('ethics', 'Ethics', { rows: 2, hint: 'Permits, or why there are no people in the images.' })}
                </div>
              ))}
            </div>
          )}
          {section === 4 && inputDir && (
            catalog ? (
              <GalleryCatalogEditor
                known={catalog.known} images={catalog.images} byImage={catalog.byImage} orphans={catalog.orphans} dirty={dirty} saving={saving}
                error={saveError} csv={csvNow} onChange={(byImage, orphans) => { setCatalog({ ...catalog, byImage, orphans }); setSaveError(null) }} onSave={() => void saveCatalog()}
              />
            ) : catalogError ? <p role="alert" className="text-sm text-red-600 dark:text-red-400">{catalogError}</p>
              : <p className="text-sm text-zinc-500">Reading the catalog…</p>
          )}
        </div>
      </div>
    </div>
  )
}
