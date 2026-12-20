import { useEffect, useState } from 'react'

/** Walks through a page. Each stop has a `message` and the id of the card to light up. */
export function useTour(stops) {
  const [position, setPosition] = useState(-1)
  const stop = stops[position]
  const target = stop?.target

  useEffect(() => {
    const card = target && document.getElementById(target)
    if (!card) return undefined
    card.classList.add('lit')
    card.scrollIntoView({ block: 'center', behavior: 'smooth' })
    return () => card.classList.remove('lit')
  }, [target])

  return {
    stop,
    progress: `${position + 1} / ${stops.length}`,
    isLast: position === stops.length - 1,
    next: () => setPosition(position + 1 < stops.length ? position + 1 : -1),
    end: () => setPosition(-1),
  }
}
