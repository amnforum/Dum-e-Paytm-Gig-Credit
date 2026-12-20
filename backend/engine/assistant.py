"""Explains decisions in Hindi or English.

The assistant never chooses an amount. It works without an OpenAI key, using local rules.
"""

import json
import logging
import os
import re

from openai import OpenAI, OpenAIError

log = logging.getLogger(__name__)

REASONS = {
    "steady": ("A normal week, so the usual amount goes to your loan.",
               "यह सामान्य हफ़्ता था, इसलिए लोन में सामान्य रकम जाएगी।"),
    "good_week": ("You earned more than usual, so a little extra goes to your loan. This gives you more room later.",
                  "आपने आम से ज़्यादा कमाया, इसलिए लोन में थोड़ा ज़्यादा जाएगा। इससे आगे आपको ज़्यादा सुविधा रहेगी।"),
    "bad_week": ("Your income was lower this week, so the amount is lower too.",
                 "इस हफ़्ते कमाई कम रही, इसलिए रकम भी कम है।"),
    "careful_month": ("We kept this week's amount lower to suit next month's income.",
                      "अगले महीने की कमाई को देखते हुए इस हफ़्ते की रकम कम रखी है।"),
    "living_money_first": ("Your essential expenses come first, so nothing is due this week. Your record stays clear.",
                           "आपके ज़रूरी खर्च पहले आते हैं, इसलिए इस हफ़्ते कुछ नहीं देना है। आपका रिकॉर्ड साफ़ रहेगा।"),
    "no_income": ("There is no new income since the last payment, so nothing is due this week. Your record stays clear.",
                  "पिछले पेमेंट के बाद नई कमाई नहीं आई, इसलिए इस हफ़्ते कुछ नहीं देना है। आपका रिकॉर्ड साफ़ रहेगा।"),
    "low_balance": ("This payment could not be completed from your account. We will work out a new amount next week.",
                    "यह पेमेंट आपके खाते से पूरा नहीं हो पाया। अगले हफ़्ते हम नई रकम तय करेंगे।"),
    "bank_failed": ("The bank could not complete the payment. Your record is not affected. We will try again next week.",
                    "बैंक पेमेंट पूरा नहीं कर पाया। आपके रिकॉर्ड पर कोई असर नहीं है। अगले हफ़्ते फिर कोशिश होगी।"),
    "autopay_off": ("AutoPay is off. You can pay this week's amount with one tap, or turn AutoPay on again.",
                    "ऑटोपे बंद है। आप एक टैप से इस हफ़्ते की रकम चुका सकते हैं, या ऑटोपे फिर चालू कर सकते हैं।"),
    "skipped": ("You skipped this week. Nothing was taken and nothing extra is charged.",
                "आपने यह हफ़्ता छोड़ दिया। कुछ नहीं कटा और कोई अतिरिक्त शुल्क नहीं है।"),
    "missed": ("Last week's payment is pending. You can pay now, or contact us if you need help. There is no late fee.",
               "पिछले हफ़्ते का पेमेंट बाकी है। आप अभी चुका सकते हैं, या मदद के लिए हमसे बात कर सकते हैं। कोई लेट फ़ीस नहीं है।"),
    "paid_by_you": ("Thank you! Your payment has reached the lender.",
                    "धन्यवाद! आपका पेमेंट लोन कंपनी तक पहुँच गया।"),
    "loan_closed": ("Your loan is fully repaid. Well done!",
                    "आपका लोन पूरा चुक गया। बधाई हो!"),
}


def explain(reason: str) -> dict:
    english, hindi = REASONS[reason]
    return {"en": english, "hi": hindi}


class Assistant:
    def __init__(self):
        self._client = OpenAI(timeout=8, max_retries=1) if os.getenv("OPENAI_API_KEY") else None
        self._model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    def answer(self, question: str, debit: dict) -> dict:
        """Answer a question about the latest weekly debit, using only its real numbers."""
        facts = {"earned_since_last_debit": debit["income"], "to_loan": debit["amount"], "left_to_repay": debit["remaining"],
                 "why": explain(debit["reason"])["en"]}
        reply = self._ask_openai(
            "You are a polite bank assistant. Explain a loan repayment to an Indian gig worker. Use only these facts and "
            f"copy numbers exactly: {json.dumps(facts)}. Two short, simple sentences about the worker's loan. Call the "
            "worker 'you', in Hindi 'आप'. Never promise anything. Always reply in both languages, whatever the question is "
            'written in. Reply in JSON: {"en": "simple English", "hi": "simple everyday Hindi, only in Devanagari script"}.',
            question)
        if (reply and all(isinstance(reply.get(key), str) for key in ("en", "hi"))
                and _numbers_match(reply, facts) and _is_hindi(reply["hi"])):
            return {"en": reply["en"], "hi": reply["hi"]}
        return explain(debit["reason"])

    def _ask_openai(self, instructions: str, text: str) -> dict | None:
        if not self._client:
            return None
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                response_format={"type": "json_object"},
                messages=[{"role": "system", "content": instructions}, {"role": "user", "content": text[:500]}],
            )
            reply = json.loads(response.choices[0].message.content)
            return reply if isinstance(reply, dict) else None
        except (OpenAIError, json.JSONDecodeError, TypeError) as error:
            log.warning("OpenAI was not used: %s", type(error).__name__)
            return None


def _numbers_match(reply: dict, facts: dict) -> bool:
    """Reject any reply that contains a number we did not supply."""
    allowed = set(re.findall(r"\d+", json.dumps(facts)))
    return set(re.findall(r"\d+", _plain_digits(f"{reply['en']} {reply['hi']}"))) <= allowed


def _is_hindi(text: str) -> bool:
    """Hindi in English letters is hard to read, and the Hindi voice cannot say it. Words like EMI are fine."""
    return len(re.findall(r"[\u0900-\u097F]", text)) > len(re.findall(r"[A-Za-z]", text))


def _plain_digits(text: str) -> str:
    return text.translate(str.maketrans("०१२३४५६७८९", "0123456789")).replace(",", "")
