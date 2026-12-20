import { useCallback, useEffect, useRef, useState } from 'react'
import { speak, stopSpeaking } from './speech'

// Which letters make which mouth shape, in English and Hindi. A close match is enough for a cartoon face.
const LETTERS = {
  closed: 'mbpमबपभफ',
  open: 'aअआाहक',
  wide: 'eiyइईएऐिीेैय',
  round: 'ouwqउऊओऔुूोौव',
  teeth: 'fvsztdnlrcjgkxhसशषतदनलरजचगटडथधखघछझठढण',
}
const SHAPES = Object.fromEntries(
  Object.entries(LETTERS).flatMap(([shape, letters]) => [...letters].map((letter) => [letter, shape])),
)
const FRAME = 80 // Milliseconds each mouth shape stays on screen
const LETTERS_PER_SECOND = { en: 14, hi: 11 }

export const mouthFor = (letter) => SHAPES[letter?.toLowerCase()] ?? 'rest'

/** Says a message aloud and returns the mouth shape to draw at each moment. */
export function useLipSync(text, language) {
  const [mouth, setMouth] = useState('rest')
  const [speaking, setSpeaking] = useState(false)
  const [error, setError] = useState('')
  const timer = useRef()

  const stop = useCallback(() => {
    clearInterval(timer.current)
    stopSpeaking()
    setMouth('rest')
    setSpeaking(false)
  }, [])

  // A new message or language ends the old speech.
  useEffect(() => {
    setError('')
    return stop
  }, [text, language, stop])

  const say = () => {
    setError('')
    // The mouth moves at an average pace, and each spoken word the browser reports puts it back in step.
    let word = { letter: 0, time: 0 }
    setSpeaking(true)
    speak(text, language, {
      onStart: () => {
        word = { letter: 0, time: performance.now() }
        clearInterval(timer.current)
        timer.current = setInterval(() => {
          const passed = ((performance.now() - word.time) / 1000) * LETTERS_PER_SECOND[language]
          setMouth(mouthFor(text[word.letter + Math.floor(passed)]))
        }, FRAME)
      },
      onWord: (letter) => { word = { letter, time: performance.now() } },
      onEnd: (problem) => {
        clearInterval(timer.current)
        setMouth('rest')
        setSpeaking(false)
        if (problem) setError(problem)
      },
    })
  }

  return { mouth, speaking, error, say, stop }
}
