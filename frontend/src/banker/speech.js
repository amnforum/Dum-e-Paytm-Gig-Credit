const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition

export const canListen = Boolean(Recognition)

/** Listen once in Hindi. Hinglish and English amounts are understood too. */
export function listen() {
  return new Promise((resolve, reject) => {
    const recognition = new Recognition()
    recognition.lang = 'hi-IN'
    recognition.onresult = (event) => resolve(event.results[0][0].transcript)
    recognition.onerror = () => reject(new Error('Could not hear you. Please type instead.'))
    recognition.onend = () => reject(new Error('Could not hear you. Please type instead.'))
    recognition.start()
  })
}

export const canSpeak = 'speechSynthesis' in window
// Browsers load their voices late, so ask for them now to have the list ready for the first click.
if (canSpeak) window.speechSynthesis.getVoices()

// The banker is a woman. Browsers do not say which voices are, so skip the Indian male voices by name.
const MALE = /male|hemant|madhur|ravi|prabhat|rishi|aarav|arjun|kunal|rehaan/i
const isFemale = ({ name }) => /female/i.test(name) || !MALE.test(name)

const SHORTEST_SPEECH = 300 // Milliseconds
let current = null // Also keeps the browser from dropping the speech before it ends.

export function stopSpeaking() {
  current = null
  window.speechSynthesis?.cancel()
}

/** Say something aloud. `onEnd` gets a message for the user if the browser could not speak. */
export function speak(text, language, { onStart, onWord, onEnd }) {
  stopSpeaking()
  const voices = window.speechSynthesis.getVoices()
  const indian = voices.filter(({ lang }) => lang.replace('_', '-') === `${language}-IN`)
  const others = voices.filter(({ lang }) => lang.startsWith(language))
  const voice = indian.find(isFemale) ?? indian[0] ?? others.find(isFemale) ?? others[0]
  const noVoice = `This browser has no ${language === 'hi' ? 'Hindi' : 'English'} voice. Please try Chrome or Edge.`
  if (voices.length && !voice) {
    onEnd(noVoice)
    return
  }
  const speech = new SpeechSynthesisUtterance(text)
  const ifCurrent = (action) => (event) => { if (current === speech) action(event) }
  speech.lang = `${language}-IN`
  if (voice) speech.voice = voice
  let startedAt = Infinity
  speech.onstart = ifCurrent(() => { startedAt = performance.now(); onStart() })
  speech.onboundary = ifCurrent((event) => event.name !== 'sentence' && onWord(event.charIndex))
  // Without a matching voice, some browsers finish at once in silence.
  speech.onend = ifCurrent(() => onEnd(performance.now() - startedAt > SHORTEST_SPEECH ? '' : noVoice))
  speech.onerror = ifCurrent(() => onEnd('Could not play the voice. Please read the message instead.'))
  current = speech
  window.speechSynthesis.speak(speech)
}
