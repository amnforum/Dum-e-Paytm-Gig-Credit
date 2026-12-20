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
    "good_week": ("You earned more than usual, so a little extra goes to your loan. This gives you room in a bad month.",
                  "आपने आम से ज़्यादा कमाया, इसलिए लोन में थोड़ा ज़्यादा जाएगा। इससे मुश्किल महीने में राहत मिलेगी।"),
    "bad_week": ("You earned less than usual, so we take less.",
                 "आपकी कमाई आम से कम रही, इसलिए हम कम पैसे लेंगे।"),
    "careful_month": ("Next month may be slow, so we are leaving more money with you.",
                      "अगला महीना धीमा हो सकता है, इसलिए हम आपके पास ज़्यादा पैसे छोड़ रहे हैं।"),
    "living_money_first": ("You need your money for daily costs, so this week is ₹0. It does not count against you.",
                           "आपके पैसे रोज़ के खर्च के लिए ज़रूरी हैं, इसलिए इस हफ़्ते ₹0। इसका आप पर कोई बुरा असर नहीं होगा।"),
    "no_income": ("No work income came since the last payment, so this week is ₹0. It does not count against you.",
                  "पिछले पेमेंट के बाद काम की कोई कमाई नहीं आई, इसलिए इस हफ़्ते ₹0। इसका आप पर कोई बुरा असर नहीं होगा।"),
    "low_balance": ("Your bank balance was too low, so nothing was taken. We will work out a new amount next week.",
                    "बैंक में पैसे कम थे, इसलिए कुछ नहीं कटा। अगले हफ़्ते हम नई रकम तय करेंगे।"),
    "bank_failed": ("The bank could not complete the payment. This is not your fault. We will try again next week.",
                    "बैंक पेमेंट पूरा नहीं कर पाया। इसमें आपकी गलती नहीं है। अगले हफ़्ते फिर कोशिश होगी।"),
    "autopay_off": ("AutoPay is off. You can pay this week's amount with one tap, or turn AutoPay on again.",
                    "ऑटोपे बंद है। आप एक टैप से इस हफ़्ते की रकम चुका सकते हैं, या ऑटोपे फिर चालू कर सकते हैं।"),
    "skipped": ("You skipped this week. Nothing was taken and nothing extra is charged.",
                "आपने यह हफ़्ता छोड़ दिया। कुछ नहीं कटा और कोई अतिरिक्त शुल्क नहीं है।"),
    "missed": ("Last week's payment did not come. Please pay now, or tell us if something is wrong. There is no late fee.",
               "पिछले हफ़्ते का पेमेंट नहीं आया। कृपया अभी चुकाएँ, या कोई दिक्कत हो तो बताइए। कोई लेट फ़ीस नहीं है।"),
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
            "You help an Indian gig worker understand a loan repayment. Use only these facts and copy numbers "
            f"exactly: {json.dumps(facts)}. Two short, simple sentences. Never promise anything. "
            'Reply in JSON: {"en": "...", "hi": "Hindi in Devanagari"}.', question)
        if reply and all(isinstance(reply.get(key), str) for key in ("en", "hi")) and _numbers_match(reply, facts):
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


def _plain_digits(text: str) -> str:
    return text.translate(str.maketrans("०१२३४५६७८९", "0123456789")).replace(",", "")
