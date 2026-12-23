import { useState } from 'react'
import { api } from '../api'
import type { DeepCheckResult } from '../types'
import Notice, { StatusIcon } from './Notice'
import WizardStep from './WizardStep'

const btnPrimary = 'px-4 py-2 text-sm rounded bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors'
const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'

/** How many of the failures of a check are listed before "Show all". */
const SHOWN = 20

function SmallSpinner() {
  return <div className="w-4 h-4 border border-zinc-500 border-t-zinc-200 rounded-full animate-spin" />
}

function Figure({ tone, value, label }: { tone: string; value: number; label: string }) {
  return (
    <div className="rounded-lg border border-zinc-200 dark:border-zinc-700 px-4 py-3">
      <p className={`text-2xl font-bold leading-tight ${tone}`}>{value.toLocaleString()}</p>
      <p className="text-xs text-zinc-500 dark:text-zinc-400">{label}</p>
    </div>
  )
}

type Strictness = 'skip' | 'warn' | 'must'

const STRICTNESS_CHOICES: { value: Strictness; label: string }[] = [
  { value: 'skip', label: 'Skip' }, { value: 'warn', label: 'Warn' }, { value: 'must', label: 'Must pass' },
]
const STRICTNESS_ACTIVE: Record<Strictness, string> = {
  skip: 'bg-zinc-200 dark:bg-zinc-600 text-zinc-800 dark:text-zinc-100',
  warn: 'bg-amber-500 text-white',
  must: 'bg-red-600 text-white',
}
const STRICTNESS_SOFT: Record<Strictness, string> = {
  skip: 'bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300',
  warn: 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300',
  must: 'bg-red-100 dark:bg-red-900/40 text-red-800 dark:text-red-300',
}

/** One check a product offers in the second step of its source: what it looks over and how strict it is by default. */
export interface CheckDef {
  id: string
  /** What a failure of it is counted in. */
  unit: { one: string; many: string }
  label: string
  description: string
  defaultStrictness: Strictness
}

/** What running some checks answers. */
export interface CheckRun { results: DeepCheckResult[]; report_id: string | null }

export type CheckStepNumber = 1 | 2 | 3

/** The state of the two last steps of a source — which checks, how strict each, and how they went — and what runs them. */
export function useChecks(checks: CheckDef[], run: (ids: string[], strictness: Record<string, Strictness>) => Promise<CheckRun>) {
  const [strictness, setStrictness] = useState<Record<string, Strictness>>(
    () => Object.fromEntries(checks.map((c) => [c.id, c.defaultStrictness])),
  )
  const [running, setRunning] = useState(false)
  const [runError, setRunError] = useState<string | null>(null)
  const [results, setResults] = useState<DeepCheckResult[] | null>(null)
  const [reportId, setReportId] = useState<string | null>(null)
  const [openCheck, setOpenCheck] = useState<string | null>(null)
  const [showAll, setShowAll] = useState<Set<string>>(new Set())

  const runnable = checks.filter((c) => strictness[c.id] !== 'skip')
  const mustFailed = (results ?? []).some((r) => !r.ok && strictness[r.check] === 'must')

  /** Forgets what a run said, as when the source changes. */
  function forgetResults() {
    setResults(null); setReportId(null); setRunError(null)
  }

  /** Runs the checks that are not skipped; `started` is called once it begins, to show the results step. */
  async function runChecks(started: () => void) {
    setRunning(true); setRunError(null); setResults(null); setReportId(null); started()
    try {
      // How strict each one is goes along, so that a repetition runs them the same way.
      const done = await run(runnable.map((c) => c.id), strictness)
      setResults(done.results)
      setReportId(done.report_id)
      setOpenCheck(null)
      setShowAll(new Set())
    } catch (e) {
      setRunError(e instanceof Error ? e.message : 'Could not run the checks.')
    } finally {
      setRunning(false)
    }
  }

  return { strictness, setStrictness, running, runError, results, reportId, openCheck, setOpenCheck, showAll, setShowAll, runnable, mustFailed, forgetResults, runChecks }
}

export type ChecksState = ReturnType<typeof useChecks>

interface StepsProps {
  checks: CheckDef[]
  state: ChecksState
  /** The step that is open (1 is the one of the source, which the product renders). */
  open: CheckStepNumber
  setOpen: (n: CheckStepNumber) => void
  status: (n: 2 | 3) => 'locked' | 'running' | 'error' | 'open' | 'done'
  /** Moves on to the results when the checks start. */
  onStarted: () => void
  /** What the checks look over, for the line shown while they run. */
  looking: string
  /** What the step of the checks says it is for. */
  chooseDescription: string
  onContinue: () => void
}

/** The steps "Choose the checks" and "Results" of the source of a product, the same for all. */
export default function ChecksSteps({ checks, state, open, setOpen, status, onStarted, looking, chooseDescription, onContinue }: StepsProps) {
  const { strictness, setStrictness, running, runError, results, reportId, openCheck, setOpenCheck, showAll, setShowAll, runnable, mustFailed } = state
  const runChecks = () => state.runChecks(onStarted)
  const resultOf = (id: string) => results?.find((r) => r.check === id)
  const problems = (results ?? []).filter((r) => !r.ok)
  const blocking = problems.filter((r) => strictness[r.check] === 'must')
  const plural = (n: number, one: string, many: string) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`
  const opened = openCheck ? resultOf(openCheck) : undefined
  const toggle = (set: Set<string>, id: string) => { const next = new Set(set); next.has(id) ? next.delete(id) : next.add(id); return next }
  return (
    <>
      <WizardStep n={2} title="Choose the checks" status={status(2)} canEdit={!running} onEdit={() => setOpen(2)}
                  description={chooseDescription}
                  summary={<>{runnable.length} {runnable.length === 1 ? 'check' : 'checks'} to run</>}>
        <div className="rounded-lg border border-zinc-200 dark:border-zinc-700 mb-3 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-zinc-50 dark:bg-zinc-800 text-xs font-medium text-zinc-500 dark:text-zinc-400">
                <th scope="col" className="px-4 py-2.5 text-left">Check</th><th scope="col" className="px-4 py-2.5 text-center">How strict</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200 dark:divide-zinc-700">
              {checks.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 text-zinc-800 dark:text-zinc-200">
                    <span className="font-medium">{c.label}</span>
                    <span className="block text-xs text-zinc-500 dark:text-zinc-400">{c.description}.</span>
                  </td>
                  <td className="px-4 py-3 text-center">
                    <div role="radiogroup" aria-label={`How strict: ${c.label}`} className="inline-flex rounded-md border border-zinc-300 dark:border-zinc-600 overflow-hidden">
                      {STRICTNESS_CHOICES.map((choice) => (
                        <button key={choice.value} type="button" role="radio" aria-checked={strictness[c.id] === choice.value}
                                className={`px-3 py-1.5 text-xs font-medium leading-tight transition-colors ${strictness[c.id] === choice.value ? STRICTNESS_ACTIVE[choice.value] : 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-700'}`}
                                onClick={() => setStrictness((s) => ({ ...s, [c.id]: choice.value }))}>{choice.label}</button>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-2">
          <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Skip</strong> doesn't run the check · <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Warn</strong> shows the problems but lets you continue · <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Must pass</strong> blocks you until it passes.
        </p>
        <div className="flex items-center justify-between gap-3 mt-4">
          <button type="button" className={btnOutline} onClick={() => setOpen(1)}><span aria-hidden="true">← </span>Back</button>
          <button type="button" className={`${btnPrimary} flex items-center gap-2`} disabled={running} onClick={runChecks}>
            <svg aria-hidden="true" viewBox="0 0 24 24" className="h-3.5 w-3.5 fill-current"><path d="M6 4l14 8-14 8z" /></svg>
            {runnable.length === 0 ? 'Go on without checks' : 'Run checks'}
          </button>
        </div>
      </WizardStep>

      <WizardStep n={3} title="Results" status={status(3)} canEdit={!running} onEdit={() => setOpen(3)}
                  description={reportId && !running
                    ? <>Last run just now · <a className="font-medium text-blue-600 dark:text-blue-400 hover:underline" href={api.reportUrl(reportId, 'csv')} download>Download report</a></>
                    : 'How each check went, and what failed it.'}
                  summary={results && (mustFailed ? 'A check set to Must pass failed' : 'Checks run — you can continue')}
                  badge={running ? 'Checking…' : undefined} expanded={open === 3}
                  action={results && open === 3 ? (
                    <button type="button" className={`${btnOutline} flex items-center gap-2`} disabled={running} onClick={runChecks}>
                      {running ? <SmallSpinner /> : null}{running ? 'Checking…' : 'Run again'}
                    </button>
                  ) : undefined}>
        {running && (
          <div className="flex items-center gap-3 rounded border border-zinc-300 dark:border-zinc-700 px-4 py-3 text-sm text-zinc-600 dark:text-zinc-400">
            <SmallSpinner /> {looking}
          </div>
        )}
        {runError && <Notice kind="error" role="alert" className="mb-3">{runError}</Notice>}
        {results && !running && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4" aria-label="Summary">
              <Figure tone="text-zinc-900 dark:text-zinc-100" value={results.length} label="Checks run" />
              <Figure tone="text-emerald-600 dark:text-emerald-400" value={results.length - problems.length} label="Checks passed" />
              <Figure tone="text-amber-600 dark:text-amber-400" value={problems.length} label={problems.length === 1 ? 'Check with problems' : 'Checks with problems'} />
              <Figure tone="text-amber-600 dark:text-amber-400" value={problems.reduce((sum, r) => sum + r.total, 0)} label="Problems found" />
            </div>
            <Notice role="status" className="mb-4" kind={problems.length === 0 ? 'success' : blocking.length > 0 ? 'error' : 'warning'}>
              {results.length === 0
                ? 'No check was run.'
                : problems.length === 0
                  ? 'Every check passed.'
                  : <>{plural(problems.length, 'check found', 'checks found')} problems. {
                      blocking.length > 0
                        ? `${plural(blocking.length, 'is', 'are')} set to Must pass — resolve ${blocking.length === 1 ? 'it' : 'them'} to continue.`
                        : checks.some((c) => strictness[c.id] === 'must') ? 'The ones set to Must pass passed, so you can continue.' : 'None is set to Must pass, so you can continue.'
                    }</>}
            </Notice>
            <div className="max-h-[36rem] overflow-y-auto rounded-lg border border-zinc-200 dark:border-zinc-700 mb-3">
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-zinc-50 dark:bg-zinc-800 text-xs font-medium text-zinc-500 dark:text-zinc-400">
                    <th scope="col" className="px-4 py-2.5 w-12"><span className="sr-only">Status</span></th>
                    <th scope="col" className="px-4 py-2.5 text-left">Check</th>
                    <th scope="col" className="px-4 py-2.5 text-center">How strict</th>
                    <th scope="col" className="px-4 py-2.5 text-right">Result</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200 dark:divide-zinc-700">
                  {checks.map((c) => {
                    const level = strictness[c.id]
                    const r = resultOf(c.id)
                    return (
                      <tr key={c.id}>
                        <td className="pl-4 py-3 text-center align-middle">
                          {!r
                            ? <span aria-hidden="true" className="text-zinc-400 dark:text-zinc-600">–</span>
                            : r.ok
                              ? <span role="img" aria-label={`${c.label}: passed`} title="Passed" className="inline-flex text-emerald-500"><StatusIcon kind="success" className="h-5 w-5" /></span>
                              : level === 'must'
                                ? <span role="img" aria-label={`${c.label}: failed`} title="Failed — it is required to continue" className="inline-flex text-red-500"><StatusIcon kind="error" className="h-5 w-5" /></span>
                                : <span role="img" aria-label={`${c.label}: failed`} title="Failed" className="inline-flex text-amber-500"><StatusIcon kind="warning" className="h-5 w-5" /></span>}
                        </td>
                        <td className="px-4 py-3 text-zinc-800 dark:text-zinc-200">
                          <span className="font-medium">{c.label}</span>
                          <span className="block text-xs text-zinc-500 dark:text-zinc-400">{r ? r.message : `${c.description}.`}</span>
                        </td>
                        <td className="px-4 py-3 text-center">
                          <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STRICTNESS_SOFT[level]}`}>{STRICTNESS_CHOICES.find((x) => x.value === level)!.label}</span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          {!r ? <span className="text-xs text-zinc-400 dark:text-zinc-500">Skipped</span> : (
                            <button type="button" disabled={r.ok} aria-expanded={r.ok ? undefined : openCheck === c.id}
                                    aria-label={r.ok ? undefined : `${openCheck === c.id ? 'Close' : 'Open'} the failures of ${c.label}`}
                                    className="inline-flex flex-col items-end gap-0.5 enabled:hover:opacity-80" onClick={() => setOpenCheck((cur) => (cur === c.id ? null : c.id))}>
                              <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${r.ok ? 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300' : 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300'}`}>
                                {r.ok ? 'Passed' : 'Failed'}
                              </span>
                              <span className="text-xs text-zinc-500 dark:text-zinc-400">{r.ok ? '0' : `${r.total.toLocaleString('en-US')} ${r.total === 1 ? c.unit.one : c.unit.many}`}</span>
                            </button>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            {opened && !opened.ok && (
              <section aria-label={`Failures of ${opened.label}`} className="rounded-lg border border-zinc-200 dark:border-zinc-700 p-4 mb-3">
                <div className="flex items-start justify-between gap-3 mb-2">
                  <div>
                    <h5 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">{opened.label}</h5>
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">{opened.failure_message}</p>
                  </div>
                  <button type="button" className={btnOutline} onClick={() => setOpenCheck(null)}><span aria-hidden="true">← </span>Back</button>
                </div>
                <ul className="max-h-60 overflow-y-auto rounded border border-zinc-200 dark:border-zinc-800 divide-y divide-zinc-200 dark:divide-zinc-800 text-xs font-mono">
                  {(showAll.has(opened.check) ? opened.failures : opened.failures.slice(0, SHOWN)).map((item) => <li key={item} className="px-2 py-1 break-all">{item}</li>)}
                </ul>
                {!showAll.has(opened.check) && opened.failures.length > SHOWN && (
                  <button type="button" className="mt-2 text-xs text-blue-600 dark:text-blue-400 hover:underline" onClick={() => setShowAll((cur) => toggle(cur, opened.check))}>
                    Show all {opened.failures.length.toLocaleString('en-US')}
                  </button>
                )}
                {opened.truncated && <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">{opened.total.toLocaleString('en-US')} in all — the report lists the first {opened.failures.length.toLocaleString('en-US')}.</p>}
              </section>
            )}
          </>
        )}
        <div className="flex items-center justify-between gap-3 mt-4">
          <button type="button" className={btnOutline} disabled={running} onClick={() => setOpen(2)}><span aria-hidden="true">← </span>Back</button>
          <button type="button" aria-label="Continue to the metadata" className={btnPrimary} disabled={running || !results || mustFailed} onClick={onContinue}>
            Continue<span aria-hidden="true"> →</span>
          </button>
        </div>
      </WizardStep>

    </>
  )
}
