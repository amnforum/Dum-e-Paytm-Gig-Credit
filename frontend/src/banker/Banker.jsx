import { ArrowRight, Footprints, Square, Volume2 } from 'lucide-react'
import { useEffect } from 'react'
import { Choices } from '../shared'
import BankerFace from './BankerFace'
import { useLipSync } from './lipSync'
import { canSpeak } from './speech'
import { useTour } from './useTour'

const LANGUAGES = [{ value: 'hi', label: 'हिंदी' }, { value: 'en', label: 'English' }]
const NO_TOUR = []

/** A virtual banker who says what the AI decided and can walk the worker through the page. */
export default function Banker({ mood = 'neutral', message, language, setLanguage, tour: stops = NO_TOUR }) {
  const tour = useTour(stops)
  const text = (tour.stop?.message ?? message)[language]
  const { mouth, speaking, error, say, stop } = useLipSync(text, language)
  const touring = Boolean(tour.stop)

  // During a tour the banker speaks by itself. The browser allows it because the worker started the tour.
  useEffect(() => {
    if (touring && canSpeak) say()
    // Only a new text should start the voice again.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [touring, text])

  return (
    <section className={`banker ${touring ? 'touring' : ''}`} aria-label="Virtual banker">
      <BankerFace mood={touring ? 'happy' : mood} mouth={mouth} />
      <div className="banker-words">
        <p className="message" lang={language} aria-live="polite">{text}</p>
        <div className="banker-actions">
          {touring ? (
            <>
              <button className="primary small" onClick={tour.next}>
                {tour.isLast ? 'Done' : <>Next <ArrowRight size={16} /></>}
              </button>
              <span className="hint">{tour.progress}</span>
              {!tour.isLast && <button className="link" onClick={tour.end}>Skip</button>}
            </>
          ) : stops.length > 0 && (
            <button className="secondary small" onClick={tour.next}><Footprints size={16} /> Show me around</button>
          )}
          {canSpeak && (
            <button className="link" onClick={speaking ? stop : say}>
              {speaking ? <><Square size={16} /> Stop</> : <><Volume2 size={18} /> Listen</>}
            </button>
          )}
          <Choices label="Language" options={LANGUAGES} value={language} onChange={setLanguage} />
        </div>
        {error && <p className="hint" role="status">{error}</p>}
      </div>
    </section>
  )
}
