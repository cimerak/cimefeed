import { useEffect, useRef, useState } from 'react'

const button = 'cursor-pointer border border-zinc-700 px-2 py-1 font-mono text-xs text-zinc-300 hover:border-zinc-500'

/**
 * Previews pasted HTML in a sandboxed iframe. The empty sandbox blocks scripts, forms
 * and navigation, and gives the frame its own origin, so it cannot touch this page.
 */
export default function HtmlViewer() {
  const [html, setHtml] = useState('')
  const popup = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)

  // Listens on the document, so pasting works wherever the focus is while the popup is open.
  useEffect(() => {
    const onPaste = (e: ClipboardEvent) => {
      if (!popup.current?.matches(':popover-open')) return
      const pasted = e.clipboardData?.getData('text/plain')
      if (!pasted) return
      e.preventDefault()
      setHtml(pasted)
    }
    document.addEventListener('paste', onPaste)
    return () => document.removeEventListener('paste', onPaste)
  }, [])

  return (
    <>
      {/* Stacked above the markdown button. */}
      <button
        popoverTarget="html"
        aria-label="HTML viewer"
        title="HTML viewer"
        className="fixed bottom-24 left-4 flex size-8 cursor-pointer items-center justify-center rounded-full border border-zinc-700 bg-zinc-950 font-mono text-xs font-bold text-emerald-400 lg:top-24 lg:bottom-auto"
      >
        {'</>'}
      </button>
      {/* No display class here: it would override the popover's hidden state. */}
      <div
        ref={popup}
        id="html"
        popover="auto"
        aria-label="HTML viewer"
        onToggle={(e) => e.newState === 'open' && input.current?.focus()}
        className="m-auto h-[85vh] w-[min(64rem,calc(100vw-2rem))] overflow-hidden border border-zinc-700 bg-zinc-950 text-zinc-200 backdrop:bg-black/70"
      >
        <div className="flex h-full flex-col">
          <div className="flex shrink-0 items-center gap-2 border-b border-zinc-800 px-3 py-2">
            <h2 className="mr-auto font-mono text-sm font-bold text-emerald-400">html viewer</h2>
            {html && (
              <button className={button} onClick={() => setHtml('')}>
                clear
              </button>
            )}
            <button className={button} popoverTarget="html" popoverTargetAction="hide">
              close
            </button>
          </div>
          {html ? (
            <>
              <p className="shrink-0 px-3 py-1 font-mono text-xs text-zinc-500">
                Scripts are disabled. Images and styles may still load from their hosts.
              </p>
              <iframe
                title="HTML preview"
                srcDoc={html}
                sandbox=""
                className="min-h-0 w-full flex-1 bg-white"
              />
            </>
          ) : (
            <div className="p-4">
              <textarea
                ref={input}
                aria-label="Paste HTML here"
                placeholder="Paste HTML here"
                className="h-40 w-full resize-none border border-dashed border-zinc-700 bg-zinc-900 p-3 font-mono text-sm"
                value=""
                onChange={() => {}}
              />
            </div>
          )}
        </div>
      </div>
    </>
  )
}
