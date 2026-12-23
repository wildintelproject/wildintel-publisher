import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { galleryOfForm, formOfGallery, galleryFormComplete, type GalleryForm } from '../galleryCard'
import GalleryCardEditor from './GalleryCardEditor'

vi.mock('../api', () => ({ api: { galleryCatalog: vi.fn(), updateGalleryCatalog: vi.fn() } }))
import { api } from '../api'

const mocked = vi.mocked(api)
const known = { filename: 'Path', title: 'Title', alt_text: 'Alt', species: 'Species', creator: 'Creator', license: 'License' }

function Harness({ onDirty }: { onDirty: (dirty: boolean) => void }) {
  const [form, setForm] = useState<GalleryForm>(() => formOfGallery({ title: 'T', description: 'D', version: '1', license: 'CC0-1.0', authors: [{ name: 'Ana' }] } as never))
  return <GalleryCardEditor value={form} onChange={setForm} images={{ count: 3, size: 1000, with_gps: 0 }} previousVersion={null} inputDir="/work/g" onCatalogDirty={onDirty} />
}

async function openCatalog() {
  await userEvent.click(await screen.findByRole('tab', { name: /Catalog/ }))
  await screen.findByRole('table')
}

describe('the catalog tab of the gallery editor', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    mocked.galleryCatalog.mockResolvedValue({
      known, images: ['a.jpg', 'night/b.png', 'c.png'], rows: [{ filename: 'a.jpg', title: 'A fox' }, { filename: 'ghost.jpg', title: 'Nothing' }],
    })
    mocked.updateGalleryCatalog.mockResolvedValue({ ok: true })
  })

  it('has a row per image, the catalog of the folder in them, and the rows that match no image apart', async () => {
    render(<Harness onDirty={() => {}} />)
    await openCatalog()
    expect(screen.getByLabelText('title of a.jpg')).toHaveValue('A fox')
    expect(screen.getByLabelText('title of night/b.png')).toHaveValue('')
    expect(screen.getByText(/1 row matches no image: ghost\.jpg/)).toBeInTheDocument()
    expect(screen.getByText(/3 images · 3 still lack/)).toBeInTheDocument()
    expect(within(screen.getByRole('tab', { name: /Catalog/ })).getByText('1 described')).toBeInTheDocument()
  })

  it('says it is not saved after an edit, blocks going on, and saves the rows of the images and the orphans', async () => {
    const dirty = vi.fn()
    render(<Harness onDirty={dirty} />)
    await openCatalog()
    expect(screen.getByRole('button', { name: 'Save the catalog' })).toBeDisabled()

    await userEvent.type(screen.getByLabelText('alt_text of night/b.png'), 'A night')
    expect(screen.getByText(/Not saved yet/)).toBeInTheDocument()
    expect(dirty).toHaveBeenLastCalledWith(true)

    await userEvent.click(screen.getByRole('button', { name: 'Save the catalog' }))
    await waitFor(() => expect(mocked.updateGalleryCatalog).toHaveBeenCalledWith('/work/g', [
      { filename: 'a.jpg', title: 'A fox' }, { filename: 'night/b.png', alt_text: 'A night' }, { filename: 'c.png' }, { filename: 'ghost.jpg', title: 'Nothing' },
    ]))
    await waitFor(() => expect(dirty).toHaveBeenLastCalledWith(false))
    expect(screen.getByText('Saved.')).toBeInTheDocument()
  })

  it('shows what the back end refuses and keeps the edit', async () => {
    mocked.updateGalleryCatalog.mockRejectedValue(new Error('row 2: latitude \'95\' is not a number between -90 and 90'))
    render(<Harness onDirty={() => {}} />)
    await openCatalog()
    await userEvent.click(screen.getByRole('checkbox', { name: 'license' }))
    await userEvent.type(screen.getByLabelText('license of c.png'), 'x')
    await userEvent.click(screen.getByRole('button', { name: 'Save the catalog' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('between -90 and 90')
    expect(screen.getByLabelText('license of c.png')).toHaveValue('x')
  })

  it('imports a CSV and says what is wrong with one that has an unknown column', async () => {
    render(<Harness onDirty={() => {}} />)
    await openCatalog()
    const input = screen.getByLabelText('Import a catalog.csv')
    await userEvent.upload(input, new File(['filename,colour\na.jpg,red\n'], 'bad.csv', { type: 'text/csv' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('These columns are not known: colour.')

    await userEvent.upload(input, new File(['filename,species\nc.png,Red fox\n'], 'ok.csv', { type: 'text/csv' }))
    await waitFor(() => expect(screen.getByLabelText('species of c.png')).toHaveValue('Red fox'))
    expect(screen.getByLabelText('title of a.jpg')).toHaveValue('') // an import replaces the catalog
    expect(screen.getByText(/Not saved yet/)).toBeInTheDocument()
  })

  it('shows nothing of a catalog without a working copy', async () => {
    render(<GalleryCardEditor value={formOfGallery({ title: 'T' } as never)} onChange={() => {}} images={{ count: 1, size: 1, with_gps: 0 }} previousVersion={null} />)
    expect(screen.queryByRole('tab', { name: /Catalog/ })).not.toBeInTheDocument()
    expect(mocked.galleryCatalog).not.toHaveBeenCalled()
  })
})

describe('the authors of the gallery editor', () => {
  const card = { title: 'T', description: 'D', version: '1', license: 'CC0-1.0', authors: [{ name: 'Ana Ruiz', affiliation: 'Lab' }] } as never

  function Authors({ onChange }: { onChange: (form: GalleryForm) => void }) {
    const [form, setForm] = useState<GalleryForm>(() => formOfGallery(card))
    return <GalleryCardEditor value={form} onChange={(next) => { setForm(next); onChange(next) }} images={{ count: 3, size: 1000, with_gps: 0 }} previousVersion={null} inputDir="/work/g" onCatalogDirty={() => {}} />
  }

  async function openCredits() {
    await userEvent.click(await screen.findByRole('tab', { name: /Credits & Rights/ }))
  }

  it('asks for the given and the family names apart, and keeps an author given as a single name', async () => {
    let last = formOfGallery(card)
    render(<Authors onChange={(form) => { last = form }} />)
    await openCredits()
    expect(screen.getByText(/Saved as “Ana Ruiz”/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Author 1 given names'), 'Ana')
    expect(screen.getByRole('alert')).toHaveTextContent('Every author needs both its given names and its family names.')
    expect(galleryFormComplete(last)).toBe(false)
    await userEvent.type(screen.getByLabelText('Author 1 family names'), 'Ruiz')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(galleryFormComplete(last)).toBe(true)
    expect(galleryOfForm(last).authors).toEqual([expect.objectContaining({ name: 'Ana Ruiz', given_names: 'Ana', family_names: 'Ruiz' })])
  })
})
