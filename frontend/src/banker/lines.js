import { rupees } from '../api'

/** What the banker says at each step, and the mood it is said in. */
export const WELCOME = {
  mood: 'happy',
  message: {
    en: 'Hello! Your work is your proof. With your permission I will read who paid you, and find a loan that is safe for you.',
    hi: 'नमस्ते! आपका काम ही आपका सबूत है। आपकी अनुमति से मैं देखूँगा कि आपको किसने पैसे दिए, और आपके लिए सुरक्षित लोन ढूँढूँगा।',
  },
}
export const NEW_HERE = {
  mood: 'happy',
  message: {
    en: 'Welcome! You are new here, but your work is not. Add a statement from your bank or any UPI app to begin.',
    hi: 'स्वागत है! आप यहाँ नए हैं, पर आपका काम नया नहीं है। शुरू करने के लिए अपने बैंक या किसी भी UPI ऐप का स्टेटमेंट जोड़िए।',
  },
}
export const KEEP_BUILDING = {
  mood: 'caring',
  message: {
    en: 'Good start! Your portfolio has begun. I need a little more history before I can offer a safe loan.',
    hi: 'अच्छी शुरुआत! आपका पोर्टफ़ोलियो बनने लगा है। सुरक्षित लोन के लिए मुझे थोड़ी और हिस्ट्री चाहिए।',
  },
}
export const THINKING = {
  mood: 'thinking',
  message: { en: 'One moment, I am checking.', hi: 'एक मिनट, मैं देख रहा हूँ।' },
}
export const NO_SAFE_LOAN = {
  mood: 'caring',
  message: {
    en: 'I cannot offer a safe loan today. A loan now could leave you short of money for daily costs.',
    hi: 'आज मैं सुरक्षित लोन नहीं दे सकता। अभी लोन लेने से रोज़ के खर्च के लिए पैसे कम पड़ सकते हैं।',
  },
}
export const APPROVED = {
  mood: 'happy',
  message: {
    en: 'Your loan is approved! There is no fixed EMI. Once a week, AutoPay takes an amount that fits what you earned.',
    hi: 'आपका लोन मंज़ूर हो गया! कोई तय EMI नहीं है। हफ़्ते में एक बार ऑटोपे आपकी कमाई के हिसाब से रकम लेगा।',
  },
}
export const offerOf = (limit) => ({
  mood: 'happy',
  message: {
    en: `Good news! You can safely borrow up to ${rupees(limit)}. Try different amounts before you apply.`,
    hi: `अच्छी खबर! आप ${rupees(limit)} तक सुरक्षित लोन ले सकते हैं। अप्लाई करने से पहले अलग-अलग रकम आज़माइए।`,
  },
})

// Each stop of a walkthrough names the card to light up.
export const CONNECT_TOUR = [
  {
    target: 'your-history',
    message: {
      en: 'Start here. Your Paytm payments are read for you. You can also add a statement from any other bank or UPI app.',
      hi: 'यहाँ से शुरू कीजिए। आपके Paytm पेमेंट अपने आप पढ़े जाते हैं। किसी दूसरे बैंक या UPI ऐप का स्टेटमेंट भी जोड़ सकते हैं।',
    },
  },
  {
    target: 'what-we-read',
    message: {
      en: 'I look at who paid you in the last 6 months. Money from friends, refunds and loans are not counted as income.',
      hi: 'मैं देखता हूँ कि पिछले 6 महीने में आपको किसने पैसे दिए। दोस्तों के पैसे, रिफ़ंड और लोन कमाई में नहीं गिने जाते।',
    },
  },
  {
    target: 'what-you-get',
    message: {
      en: 'Then you get a work portfolio, and a loan amount that is safe for you. No salary slip is needed.',
      hi: 'फिर आपको वर्क पोर्टफ़ोलियो मिलता है, और आपके लिए सुरक्षित लोन की रकम। सैलरी स्लिप की ज़रूरत नहीं है।',
    },
  },
]
export const LIMIT_TOUR = [
  {
    target: 'work-score',
    message: {
      en: 'This is your work score. It shows what is strong in your income and what can get better.',
      hi: 'यह आपका वर्क स्कोर है। इसमें दिखता है कि आपकी कमाई में क्या मज़बूत है और क्या बेहतर हो सकता है।',
    },
  },
  {
    target: 'your-plan',
    message: {
      en: 'Move the amount. You see how safe each loan is before you apply.',
      hi: 'रकम बदलिए। अप्लाई करने से पहले दिखता है कि हर लोन कितना सुरक्षित है।',
    },
  },
  {
    target: 'work-profile',
    message: {
      en: 'This is your work portfolio. It shows what you earn, from whom, and how the next months may look.',
      hi: 'यह आपका वर्क पोर्टफ़ोलियो है। इसमें आपकी कमाई, वह कहाँ से आती है, और अगले महीनों का अनुमान दिखता है।',
    },
  },
]
export const LOAN_TOUR = [
  {
    target: 'monthly-guide',
    message: {
      en: 'This shows how your next 30 days may look after the loan and your usual costs.',
      hi: 'यह दिखाता है कि लोन और आपके खर्च के बाद अगले 30 दिन कैसे रह सकते हैं।',
    },
  },
  {
    target: 'this-week',
    message: {
      en: 'This is the weekly payment. I tell you the amount a day before. It is never more than 30 percent of what you earned.',
      hi: 'यह हफ़्ते का पेमेंट है। रकम मैं एक दिन पहले बता देता हूँ। यह आपकी कमाई के 30 प्रतिशत से ज़्यादा कभी नहीं होती।',
    },
  },
  {
    target: 'progress',
    message: {
      en: 'And here is your progress. The blue line is what you still owe.',
      hi: 'और यहाँ आपकी प्रगति है। नीली लाइन बताती है कि कितना लोन बाकी है।',
    },
  },
]

const REFUSALS = {
  lender_offline: {
    en: 'The lender is not responding. Nothing was charged. Please try again later.',
    hi: 'लोन कंपनी से जवाब नहीं मिल रहा। कोई पैसा नहीं कटा। कृपया थोड़ी देर बाद कोशिश करें।',
  },
  lender_policy: {
    en: 'The lender did not approve this request.',
    hi: 'लोन कंपनी ने यह लोन मंज़ूर नहीं किया।',
  },
  bank_check_needed: {
    en: 'The lender needs your bank to confirm this statement, because a file can be changed. Nothing was charged.',
    hi: 'लोन कंपनी को आपके बैंक से इस स्टेटमेंट की पुष्टि चाहिए, क्योंकि फ़ाइल बदली जा सकती है। कोई पैसा नहीं कटा।',
  },
  too_large: {
    en: 'This amount is too high for your slow months.',
    hi: 'कम कमाई वाले महीनों के लिए यह रकम बहुत ज़्यादा है।',
  },
}
export const refusalOf = (decision) => ({ mood: 'caring', message: REFUSALS[decision] })

const DEBIT_MOODS = { steady: 'neutral', good_week: 'happy', loan_closed: 'happy', paid_by_you: 'happy', skipped: 'neutral' }
export const debitMood = (reason) => DEBIT_MOODS[reason] ?? 'caring'

// Said instead of the weekly message when the loan needs more than a reminder.
const CARE = {
  income_missing: {
    en: 'I have not seen any work income for some time. If you are paid in another account now, please add it.',
    hi: 'कुछ समय से काम की कोई कमाई नहीं दिखी। अगर अब पैसे दूसरे खाते में आते हैं, तो कृपया उसे जोड़िए।',
  },
  call: {
    en: 'Some payments were missed. Our team will call you to find an easier plan. There is no late fee.',
    hi: 'कुछ पेमेंट छूट गए हैं। हमारी टीम आसान प्लान के लिए आपको कॉल करेगी। कोई लेट फ़ीस नहीं है।',
  },
  lender: {
    en: 'This loan is long overdue, so the lender will now speak with you. You can still pay here at any time.',
    hi: 'इस लोन में बहुत देर हो गई है, इसलिए अब लोन कंपनी आपसे बात करेगी। आप यहाँ कभी भी चुका सकते हैं।',
  },
}
export const careLine = (step) => CARE[step] && { mood: 'caring', message: CARE[step] }
