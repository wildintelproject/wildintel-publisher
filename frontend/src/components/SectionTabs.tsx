import type { ReactNode } from 'react'
import { tabId } from '../sectionTabs'

export interface SectionTab {
  id: string
  title: string
  /** What the tab says of its section: a tick, "Required", "2 filled"… */
  status?: ReactNode
}

interface Props {
  tabs: readonly SectionTab[]
  /** The index of the tab that is open. */
  section: number
  onChange: (section: number) => void
  ariaLabel: string
}

/** The tabs of an editor of sections. The open one is joined to the panel below it; the others show whether their section is done. */
export default function SectionTabs({ tabs, section, onChange, ariaLabel }: Props) {
  return (
    <div role="tablist" aria-label={ariaLabel} className="flex flex-wrap items-end gap-1 px-1">
      {tabs.map((tab, index) => {
        const open = section === index
        return (
          <button
            key={tab.id} id={tabId(tab.id)} type="button" role="tab" aria-selected={open} aria-controls="section-tab-panel"
            tabIndex={open ? 0 : -1} onClick={() => onChange(index)}
            onKeyDown={(event) => {
              if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return
              event.preventDefault()
              onChange((index + (event.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length)
            }}
            className={`relative flex items-center gap-2.5 px-4 sm:px-5 py-3 text-sm font-semibold rounded-t-xl border border-b-0 transition-colors ${open
              ? 'z-10 -mb-px bg-white dark:bg-zinc-900 border-zinc-200 dark:border-zinc-700 text-blue-600 dark:text-blue-400 pb-[calc(0.75rem+1px)]'
              : 'border-transparent text-zinc-500 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800/60'}`}
          >
            <span className="font-mono text-xs opacity-70">{String(index + 1).padStart(2, '0')}</span>
            <span>{tab.title}</span>
            {tab.status}
          </button>
        )
      })}
    </div>
  )
}
