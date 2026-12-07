import Notice from './Notice'
import { describeCounts } from '../publications'
import type { ChangeConflict, PublicationComparison } from '../types'

const FIELD_NAMES: Record<string, string> = {
  name: 'Name', title: 'Title', description: 'Description', homepage: 'Homepage', publisher: 'Publisher',
  rights_holder: 'Rights holder', roles: 'Contributor roles', funding: 'Funding', acknowledgements: 'Acknowledgements',
  license: 'License', authors: 'Authors', copyright_holders: 'Copyright holders',
}

function show(value: unknown): string {
  if (value === null || value === undefined) return '(empty)'
  return typeof value === 'string' ? value : JSON.stringify(value)
}

/** Fields edited before that the source has changed too: the user's value is in the form, the source's is offered. */
export function ConflictNotices({ conflicts, onUseSource, canUse = () => true }: {
  conflicts: ChangeConflict[]
  onUseSource: (conflict: ChangeConflict) => void
  /** Whether the form can take the source's value. */
  canUse?: (conflict: ChangeConflict) => boolean
}) {
  return (
    <div className="space-y-2">
      {conflicts.map((conflict) => (
        <Notice key={conflict.field} kind="warning" role="status" action={canUse(conflict) && (
          <button type="button" className="underline underline-offset-2" onClick={() => onUseSource(conflict)}>Use the source’s</button>
        )}>
          <strong>{FIELD_NAMES[conflict.field] ?? conflict.field}</strong> has changed in the source to «{show(conflict.theirs)}».
          Yours is kept: «{show(conflict.yours)}».
        </Notice>
      ))}
    </div>
  )
}

/** How much there is now beside the last version. Equal numbers do not say that nothing changed. */
export function ComparisonNotice({ comparison }: { comparison: PublicationComparison }) {
  if (Object.keys(comparison.current).length === 0 && Object.keys(comparison.previous).length === 0) return null
  return (
    <Notice kind="info" role="status">
      <p>
        Last version{comparison.previous_version ? ` (${comparison.previous_version})` : ''}:{' '}
        {describeCounts(comparison.previous) || 'not recorded'}.
      </p>
      <p>Now: {describeCounts(comparison.current) || 'not counted'}.</p>
      <p className="text-xs">Only numbers are compared: a corrected classification, for example, may leave them equal.</p>
    </Notice>
  )
}
