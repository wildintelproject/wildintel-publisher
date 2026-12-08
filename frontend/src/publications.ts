import type { PublicationRecord, PublicationSource, PublicationTarget } from './types'

export const REPO_NAMES: Record<PublicationTarget['repo'], string> = {
  hfh: 'Hugging Face Hub', zenodo: 'Zenodo', b2share: 'B2SHARE', gbif: 'GBIF',
}

export const PRODUCT_NAMES: Record<string, string> = {
  camtrapdp: 'Camtrap DP', yolo: 'AI Dataset', software: 'Software Application',
}

/** Where a product comes from, in one line. */
export function describeSource(source: PublicationSource): string {
  const p = source.params
  switch (source.kind) {
    case 'local': return `Folder ${String(p.path ?? '')}`
    case 'zip': return `Zip file ${String(p.path ?? '')}`
    case 'git': return `Git repository ${String(p.url ?? '')}`
    case 'archive': return `Zip archive ${String(p.url ?? '')}`
    case 'agouti': return `Agouti project ${String(p.project_id ?? '')} (${String(p.url ?? '')})`
    case 'trapper':
      return `Trapper project ${String(p.project_id ?? '')}, deployment ${String(p.deployment_id ?? '')}`
        + `${p.include_events === false ? ', without events' : ''} (${String(p.url ?? '')})`
  }
}

export function lastVersion(record: PublicationRecord) {
  return record.versions[record.versions.length - 1]
}

/** One identifier of the last version, enough to look up the others. */
export function identifierToLookUp(record: PublicationRecord): { repo: PublicationTarget['repo']; identifier: string } | null {
  const targets = lastVersion(record)?.targets ?? []
  for (const repo of ['zenodo', 'b2share', 'hfh', 'gbif'] as const) {
    const target = targets.find((t) => t.repo === repo)
    const identifier = repo === 'hfh' ? target?.id : target?.url ?? target?.id
    if (identifier) return { repo, identifier }
  }
  return null
}

export function describeCounts(counts: Record<string, number>): string {
  return Object.entries(counts).map(([what, number]) => `${number.toLocaleString('en-US')} ${what}`).join(', ')
}
