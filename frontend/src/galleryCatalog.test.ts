import { describe, expect, it } from 'vitest'
import { csvOfRows, matchRows, missingOf, parseCsv, rowsOfCsv, rowsToSave, type CatalogRow } from './galleryCatalog'

const known = { filename: 'Path', title: 'T', caption: 'C', alt_text: 'A', tags: 'G', creator: 'P' }

describe('galleryCatalog', () => {
  it('reads quoted cells with commas, quotes and line breaks, and a BOM', () => {
    expect(parseCsv('\uFEFFfilename,caption\r\na.jpg,"A, ""fox""\nat night"\n\n')).toEqual([['filename', 'caption'], ['a.jpg', 'A, "fox"\nat night']])
  })

  it('refuses a file with no filename column or with an unknown column, and says which', () => {
    expect(rowsOfCsv('title\nA\n', known)).toEqual({ error: expect.stringContaining('filename column') })
    expect(rowsOfCsv('filename,colour\na.jpg,red\n', known)).toEqual({ error: 'These columns are not known: colour.' })
    expect(rowsOfCsv('', known)).toEqual({ error: 'The file is empty.' })
  })

  it('goes from rows to CSV and back unchanged, writing only the columns that are used, in order', () => {
    const rows: CatalogRow[] = [{ filename: 'a.jpg', tags: 'night;wet', title: 'A, B' }, { filename: 'b.jpg' }, { filename: 'c.jpg', title: 'C' }]
    const csv = csvOfRows(rows, known)
    expect(csv).toBe('filename,title,tags\na.jpg,"A, B",night;wet\nc.jpg,C,\n')
    expect(rowsOfCsv(csv, known)).toEqual({ rows: [{ filename: 'a.jpg', title: 'A, B', tags: 'night;wet' }, { filename: 'c.jpg', title: 'C' }] })
    expect(csvOfRows([{ filename: 'b.jpg' }], known)).toBe('')
  })

  it('matches a row by its path, by images/ and by its name if only one image has it; the rest are orphans', () => {
    const images = ['a.jpg', 'night/b.png', 'night/c.png', 'day/c.png']
    const { byImage, orphans } = matchRows([
      { filename: 'a.jpg', title: '1' }, { filename: 'images/night/b.png', title: '2' }, { filename: 'b.png', title: '3' },
      { filename: 'c.png', title: '4' }, { filename: 'ghost.jpg', title: '5' },
    ], images)
    expect(byImage['a.jpg'].title).toBe('1')
    expect(byImage['night/b.png'].title).toBe('3') // the later row for the same image wins, as with a name alone
    expect(byImage['night/c.png']).toBeUndefined()
    expect(orphans.map((row) => row.filename)).toEqual(['c.png', 'ghost.jpg'])
  })

  it('saves a row for each image with its path, and keeps the orphans', () => {
    const rows = rowsToSave({ 'a.jpg': { filename: 'a', title: 'A' } }, [{ filename: 'ghost.jpg', title: 'G' }], ['a.jpg', 'b.jpg'])
    expect(rows).toEqual([{ filename: 'a.jpg', title: 'A' }, { filename: 'b.jpg' }, { filename: 'ghost.jpg', title: 'G' }])
  })

  it('says what is still lacking among the columns shown', () => {
    expect(missingOf({ filename: 'a', alt_text: 'x' }, ['alt_text', 'creator'])).toEqual(['creator'])
    expect(missingOf(undefined, ['title'])).toEqual([])
  })
})
