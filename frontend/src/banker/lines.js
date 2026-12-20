import { rupees } from '../api'

/** What the banker says at each step, and the mood it is said in. */
export const WELCOME = {
  mood: 'happy',
  message: {
    en: 'Hello! Your work is your proof. With your permission I will read who paid you, and find a loan that fits you.',
    hi: 'नमस्ते! आपका काम ही आपका सबूत है। आपकी अनुमति से मैं देखूँगी कि आपको किसने पैसे दिए, और आपके लिए सही लोन ढूँढूँगी।',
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
    en: 'Good start! Your portfolio has begun. I need a little more history to prepare your limit.',
    hi: 'अच्छी शुरुआत! आपका पोर्टफ़ोलियो बनने लगा है। आपकी लिमिट तैयार करने के लिए मुझे थोड़ी और हिस्ट्री चाहिए।',
  },
}
export const THINKING = {
  mood: 'thinking',
  message: { en: 'One moment, I am checking.', hi: 'एक मिनट, मैं देख रही हूँ।' },
}
export const NO_SAFE_LOAN = {
  mood: 'caring',
  message: {
    en: 'Your limit is not ready yet. Your portfolio is saved, and your work score shows what can raise your limit.',
    hi: 'आपकी लिमिट अभी तैयार नहीं है। आपका पोर्टफ़ोलियो सेव है, और वर्क स्कोर दिखाता है कि लिमिट कैसे बढ़ सकती है।',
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
    en: `Good news! You are eligible for up to ${rupees(limit)}. Try different amounts before you apply.`,
    hi: `अच्छी खबर! आप ${rupees(limit)} तक के लोन के लिए योग्य हैं। अप्लाई करने से पहले अलग-अलग रकम आज़माइए।`,
  },
})

// Each stop of a walkthrough names the card to light up.
export const connectTour = ({ history, received }) => [
  ...(history ? [{
    target: 'money-in',
    message: {
      en: `In the last 6 months you received ${rupees(received.total)} in ${received.count} payments. This is your proof of work.`,
      hi: `पिछले 6 महीने में आपको ${received.count} पेमेंट में ${rupees(received.total)} मिले। यही आपके काम का सबूत है।`,
    },
  }] : []),
  {
    target: 'your-history',
    message: {
      en: 'Your Paytm payments are read for you. You can also add a statement from any other bank or UPI app.',
      hi: 'आपके Paytm पेमेंट अपने आप पढ़े जाते हैं। किसी दूसरे बैंक या UPI ऐप का स्टेटमेंट भी जोड़ सकते हैं।',
    },
  },
  {
    target: 'what-we-read',
    message: {
      en: 'I look at who paid you in the last 6 months. Money from friends, refunds and loans are not counted as income.',
      hi: 'मैं देखती हूँ कि पिछले 6 महीने में आपको किसने पैसे दिए। दोस्तों के पैसे, रिफ़ंड और लोन कमाई में नहीं गिने जाते।',
    },
  },
  {
    target: 'what-you-get',
    message: {
      en: 'Then you get a work portfolio, and a loan amount that fits you. No salary slip is needed.',
      hi: 'फिर आपको वर्क पोर्टफ़ोलियो मिलता है, और आपके लिए सही लोन की रकम। सैलरी स्लिप की ज़रूरत नहीं है।',
    },
  },
  ...(history ? [{
    target: 'consent',
    message: {
      en: 'Nothing is checked without your permission. Press this button when you are ready.',
      hi: 'आपकी अनुमति के बिना कुछ नहीं देखा जाता। तैयार हों तो यह बटन दबाइए।',
    },
  }] : []),
]
export const limitTour = ({ profile }, plan) => [
  {
    target: 'work-score',
    message: {
      en: `Your work score is ${profile.score.total} out of 100. It shows what is strong in your income and what can get better.`,
      hi: `आपका वर्क स्कोर 100 में से ${profile.score.total} है। इसमें दिखता है कि आपकी कमाई में क्या मज़बूत है और क्या बेहतर हो सकता है।`,
    },
  },
  {
    target: 'your-plan',
    message: {
      en: `You can borrow up to ${rupees(profile.safe_limit)}. ${plan ? `In a usual week you earn ${rupees(plan.examples[1].income)}, and ${rupees(plan.examples[1].to_loan)} goes to the loan. ` : ''}Move the amount to compare.`,
      hi: `आप ${rupees(profile.safe_limit)} तक का लोन ले सकते हैं। ${plan ? `आम हफ़्ते में आप ${rupees(plan.examples[1].income)} कमाते हैं, और ${rupees(plan.examples[1].to_loan)} लोन में जाते हैं। ` : ''}रकम बदलकर देखिए।`,
    },
  },
  {
    target: 'work-profile',
    message: {
      en: `You earn about ${rupees(profile.monthly_income)} a month. This portfolio shows from whom, and how the next months may look.`,
      hi: `आप महीने में लगभग ${rupees(profile.monthly_income)} कमाते हैं। इस पोर्टफ़ोलियो में दिखता है कि कमाई कहाँ से आती है, और अगले महीनों का अनुमान।`,
    },
  },
]
export const loanTour = ({ loan, debits, guide }) => [
  {
    target: 'monthly-guide',
    message: {
      en: `In the next 30 days you may earn about ${rupees(guide.expected)}. About ${rupees(guide.to_loan)} of it goes to the loan.`,
      hi: `अगले 30 दिन में आप लगभग ${rupees(guide.expected)} कमा सकते हैं। उसमें से लगभग ${rupees(guide.to_loan)} लोन में जाएँगे।`,
    },
  },
  {
    target: 'this-week',
    message: {
      en: `You earned ${rupees(debits.at(-1).income)}, so this week's payment is ${rupees(debits.at(-1).amount)}. I tell you a day before. It is never more than 30 percent of what you earned.`,
      hi: `आपने ${rupees(debits.at(-1).income)} कमाए, इसलिए इस हफ़्ते का पेमेंट ${rupees(debits.at(-1).amount)} है। रकम मैं एक दिन पहले बता देती हूँ। यह कमाई के 30 प्रतिशत से ज़्यादा कभी नहीं होती।`,
    },
  },
  {
    target: 'progress',
    message: {
      en: `You have repaid ${rupees(loan.due - loan.remaining)} of ${rupees(loan.due)}. The blue line shows what is left.`,
      hi: `आप ${rupees(loan.due)} में से ${rupees(loan.due - loan.remaining)} चुका चुके हैं। नीली लाइन बताती है कि कितना बाकी है।`,
    },
  },
]

const REFUSALS = {
  lender_offline: {
    en: 'The lender is not responding. Nothing was charged. Please try again later.',
    hi: 'लोन कंपनी से जवाब नहीं मिल रहा। कोई पैसा नहीं कटा। कृपया थोड़ी देर बाद कोशिश करें।',
  },
  lender_policy: {
    en: 'The lender could not approve this request today. Your portfolio stays valid.',
    hi: 'लोन कंपनी आज यह लोन मंज़ूर नहीं कर पाई। आपका पोर्टफ़ोलियो मान्य है।',
  },
  bank_check_needed: {
    en: 'The lender needs your bank to confirm this statement, because a file can be changed. Nothing was charged.',
    hi: 'लोन कंपनी को आपके बैंक से इस स्टेटमेंट की पुष्टि चाहिए, क्योंकि फ़ाइल बदली जा सकती है। कोई पैसा नहीं कटा।',
  },
  too_large: {
    en: 'This amount is above your current limit. Please choose the suggested amount.',
    hi: 'यह रकम आपकी मौजूदा लिमिट से ज़्यादा है। कृपया सुझाई गई रकम चुनिए।',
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
    en: 'Some payments are pending. Our team will call you to agree a plan that fits. There is no late fee.',
    hi: 'कुछ पेमेंट बाकी हैं। हमारी टीम आसान प्लान के लिए आपको कॉल करेगी। कोई लेट फ़ीस नहीं है।',
  },
  lender: {
    en: 'The lender will now contact you about this loan. You can still pay here at any time.',
    hi: 'अब लोन कंपनी इस लोन के बारे में आपसे बात करेगी। आप यहाँ कभी भी चुका सकते हैं।',
  },
}
export const careLine = (step) => CARE[step] && { mood: 'caring', message: CARE[step] }
