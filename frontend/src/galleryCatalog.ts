// The catalog.csv of an image gallery, as the editor holds it: one row per image, and the rows of the file that match no image.

/** The columns an author may use, in the order of the back end (see USER_COLUMNS), with what each is. */
export type KnownColumns = Record<string, string>

/** A row: the value of each column the image has something for. ``filename`` is how it is matched to its image. */
export type CatalogRow = Record<string, string>

/** What the editor shows when it starts. */
export const DEFAULT_COLUMNS = ['title', 'alt_text', 'species']

/** What is worth having for each image: a row without them says what it still lacks. */
export const WANTED_COLUMNS = ['alt_text', 'creator']

/** Splits CSV text into rows of cells, with quoted cells that hold commas, quotes ("") and line breaks.
 *
 * @param text - The CSV.
 * @returns The rows, without the blank lines.
 */
export function parseCsv(text: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  const body = text.replace(/^\uFEFF/, '')
  for (let i = 0; i < body.length; i += 1) {
    const char = body[i]
    if (quoted) {
      if (char === '"' && body[i + 1] === '"') { cell += '"'; i += 1 } else if (char === '"') quoted = false
      else cell += char
    } else if (char === '"') quoted = true
    else if (char === ',') { row.push(cell); cell = '' }
    else if (char === '\n' || char === '\r') {
      if (char === '\r' && body[i + 1] === '\n') i += 1
      row.push(cell); cell = ''
      if (row.some((value) => value.trim())) rows.push(row)
      row = []
    } else cell += char
  }
  row.push(cell)
  if (row.some((value) => value.trim())) rows.push(row)
  return rows
}

/** The rows of a catalog.csv text.
 *
 * @param text - The CSV, with a header.
 * @param known - The columns that are allowed.
 * @returns The rows, or what is wrong with the file.
 */
export function rowsOfCsv(text: string, known: KnownColumns): { rows: CatalogRow[] } | { error: string } {
  const [header, ...body] = parseCsv(text)
  if (!header) return { error: 'The file is empty.' }
  const columns = header.map((name) => name.trim())
  if (!columns.includes('filename')) return { error: 'It needs a filename column, which says what image each row is about.' }
  const unknown = columns.filter((name) => name && !(name in known))
  if (unknown.length) return { error: `These columns are not known: ${unknown.join(', ')}.` }
  const rows = body.map((cells) => {
    const row: CatalogRow = {}
    columns.forEach((name, index) => { const value = (cells[index] ?? '').trim(); if (name && value) row[name] = value })
    return row
  }).filter((row) => row.filename)
  return { rows }
}

const quote = (value: string) => (/[",\n\r]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value)

/** The catalog.csv text of some rows: the columns some row has, in the order of ``known``.
 *
 * @param rows - The rows.
 * @param known - The columns, in order.
 * @returns The CSV; empty if no row says anything besides its filename.
 */
export function csvOfRows(rows: CatalogRow[], known: KnownColumns): string {
  const kept = rows.filter((row) => row.filename && Object.keys(row).some((key) => key !== 'filename' && row[key]?.trim()))
  if (!kept.length) return ''
  const columns = ['filename', ...Object.keys(known).filter((name) => name !== 'filename' && kept.some((row) => row[name]?.trim()))]
  return [columns.join(','), ...kept.map((row) => columns.map((name) => quote(row[name]?.trim() ?? '')).join(','))].join('\n') + '\n'
}

/** Matches each row to its image: by its path under images/ or, if only one image has that name, by the name alone.
 *
 * @param rows - The rows of the file.
 * @param images - The paths of the images under images/.
 * @returns The row of each image that has one, and the rows that match no image.
 */
export function matchRows(rows: CatalogRow[], images: string[]): { byImage: Record<string, CatalogRow>; orphans: CatalogRow[] } {
  const nameOf = (path: string) => path.slice(path.lastIndexOf('/') + 1)
  const counts = new Map<string, number>()
  images.forEach((path) => counts.set(nameOf(path), (counts.get(nameOf(path)) ?? 0) + 1))
  const known = new Set(images)
  const byImage: Record<string, CatalogRow> = {}
  const orphans: CatalogRow[] = []
  for (const row of rows) {
    const name = row.filename.replace(/\\/g, '/').replace(/^images\//, '')
    if (known.has(name)) byImage[name] = row
    else {
      const matches = images.filter((path) => nameOf(path) === nameOf(name))
      if (!name.includes('/') && matches.length === 1 && counts.get(nameOf(name)) === 1) byImage[matches[0]] = row
      else orphans.push(row)
    }
  }
  return { byImage, orphans }
}

/** The rows to save: those of the images, with the path of each image as its filename, and the orphans as they were.
 *
 * @param byImage - What each image has.
 * @param orphans - The rows that match no image.
 * @param images - The images, in order.
 * @returns The rows.
 */
export function rowsToSave(byImage: Record<string, CatalogRow>, orphans: CatalogRow[], images: string[]): CatalogRow[] {
  return [...images.map((path) => ({ ...(byImage[path] ?? {}), filename: path })), ...orphans]
}

/** What an image still lacks of what is worth having, among the columns that are shown.
 *
 * @param row - Its row.
 * @param shown - The columns shown.
 * @returns The names of what is empty.
 */
export function missingOf(row: CatalogRow | undefined, shown: string[]): string[] {
  return WANTED_COLUMNS.filter((name) => shown.includes(name) && !row?.[name]?.trim())
}
