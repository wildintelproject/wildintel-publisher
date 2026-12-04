import { WEBSITE_URL } from './Footer'
import { WildintelWordmark } from './WildintelMark'

/** "A tool of the WildINTEL project", with the project's ring and name, as a link to its website. */
export default function ToolOfWildintel({ className = '' }: { className?: string }) {
  return (
    <a href={WEBSITE_URL} target="_blank" rel="noopener noreferrer" title="WildINTEL website"
       className={`flex items-center gap-3 text-sm text-zinc-500 dark:text-zinc-400 no-underline hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors ${className}`}>
      <span>A tool of the</span><WildintelWordmark size={20} /><span>project</span>
    </a>
  )
}
