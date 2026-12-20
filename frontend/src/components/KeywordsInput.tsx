import { useEffect, useState } from 'react'

const inputClass = 'w-full px-3 py-2.5 text-sm rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'

const split = (text: string) => {
  const seen = new Set<string>()
  return text.split(',').map((word) => word.trim()).filter((word) => {
    if (!word || seen.has(word.toLowerCase())) return false
    seen.add(word.toLowerCase())
    return true
  })
}

/** Keywords as one text box, separated by commas. What is typed is kept as typed (a comma at the end waits for its next word);
 * the list is told to the form at each change. */
export default function KeywordsInput({ id, value, onChange }: { id: string; value: string[]; onChange: (keywords: string[]) => void }) {
  const [text, setText] = useState(value.join(', '))
  // A list that changes from outside (another dataset was read) replaces what is shown; what the typing itself made does not.
  useEffect(() => {
    setText((current) => (split(current).join('|') === value.join('|') ? current : value.join(', ')))
  }, [value])
  return (
    <input
      id={id} type="text" className={inputClass} placeholder="camera-trap, wildlife, object-detection" value={text}
      onChange={(e) => { setText(e.target.value); onChange(split(e.target.value)) }}
    />
  )
}
