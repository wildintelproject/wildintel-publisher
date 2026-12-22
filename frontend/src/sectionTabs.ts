// What the tabs of an editor of sections and the panel under them share (see components/SectionTabs).

/** The class of the panel under the tabs: it takes the border of the open tab, which is drawn open at the bottom, so that tab and panel
 * look like one sheet. */
export const tabPanelClass = 'relative rounded-b-xl rounded-tr-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 p-6 sm:p-8'

/** The id of the tab of a section, which names the panel. */
export function tabId(id: string): string {
  return `section-tab-${id}`
}
