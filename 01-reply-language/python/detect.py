"""
Design (c): code decides the reply language from the customer's latest message.

Three possible answers: "english", "hindi_devanagari" or "hinglish_latin".

1. Strip things that carry no language: invoice ids, numbers, emails, URLs, the plan names.
2. If nothing is left, or every word is a short neutral reply ("ok", "thanks", "haan"),
   keep the language decided for the customer's previous message (English if there is none).
3. If at least half of the letters are Devanagari, the reply is Hindi in Devanagari.
4. Otherwise the text is in Latin letters. It is Hinglish when it contains Hindi words from a
   fixed list: two or more, or one in a message of four words or fewer. Otherwise English.

Step 3 is reliable: the script is in the characters. Step 4 is a guess. It misses Hinglish
written without any listed word, and it can't see a language change inside one message.
The word list was written before the test messages were looked at, and is frozen by hash.
"""

import re

DEFAULT = "english"

# Short replies that say nothing about the language the customer wants.
NEUTRAL = {
    "ok", "okay", "k", "kk", "thanks", "thank", "you", "thx", "ty", "yes", "yeah", "yep", "no", "nope",
    "sure", "hmm", "cool", "great", "haan", "han", "haa", "ha", "ji", "nahi", "nhi", "theek", "thik",
    "hai", "accha", "acha", "achha", "shukriya", "dhanyavad",
}

# Common Hindi words as people write them in Latin letters. Words that are also common
# English words (do, to, me, main, the, so, bar, mat, ho) are left out on purpose.
HINDI_LATIN = {
    "hai", "hain", "hoon", "hun", "tha", "thi", "ka", "ki", "ke", "ko", "se", "mein", "mera", "meri",
    "mere", "mujhe", "muje", "mujhko", "hum", "humne", "hamara", "aap", "aapka", "aapki", "aapke",
    "apna", "apni", "apne", "kya", "kyu", "kyun", "kyon", "kaise", "kaisa", "kab", "kahan", "kaha",
    "kitna", "kitne", "kitni", "kaun", "kis", "kisi", "nahi", "nahin", "nhi", "haan", "aur", "par",
    "pe", "lekin", "magar", "bhi", "sirf", "bas", "abhi", "ab", "phir", "fir", "jab", "agar", "toh",
    "karna", "karo", "karu", "karun", "karein", "kare", "kar", "kiya", "kiye", "kijiye", "karke",
    "karta", "karti", "karte", "hua", "hui", "hue", "hota", "hoti", "hote", "raha", "rahi", "rahe",
    "gaya", "gayi", "gaye", "diya", "dena", "dijiye", "liya", "chahiye", "chahta", "chahti", "sakta",
    "sakti", "sakte", "milega", "milegi", "mila", "mili", "paisa", "paise", "pese", "dono", "ek",
    "baar", "din", "mahina", "mahine", "wala", "wali", "wale", "kuch", "sab", "sara", "sari", "saare",
    "jaldi", "bahut", "bohot", "thoda", "galat", "sahi", "batao", "bataiye", "samajh", "dekho",
    "dekhiye", "laga", "lagta", "yeh", "ye", "woh", "wo", "iska", "uska", "kat", "kata", "kate",
    "aaya", "aayi", "aaye", "bhai", "yaar", "accha", "theek",
}

STRIP = re.compile(
    r"\bINV-\d+\b|\S+@\S+|https?://\S+|\$?\d[\d,.]*|\b(?:Basic|Pro)\b",
    re.IGNORECASE,
)
LATIN_WORD = re.compile(r"[A-Za-z]+")


DANDA_AND_DIGITS = set("।॥") | {chr(c) for c in range(0x0966, 0x0970)}


def is_devanagari_letter(ch: str) -> bool:
    """A Devanagari letter or vowel sign (not a digit or the danda full stop)."""
    return "ऀ" <= ch <= "ॿ" and ch not in DANDA_AND_DIGITS


def devanagari_share(text: str) -> float:
    """Share of Devanagari characters among Devanagari and Latin letters (0 when there are none)."""
    deva = sum(1 for ch in text if is_devanagari_letter(ch))
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    return deva / (deva + latin) if deva + latin else 0.0


def classify(text: str) -> str | None:
    """The language of one message on its own, or None when it carries no signal (step 2)."""
    cleaned = STRIP.sub(" ", text)
    if devanagari_share(cleaned) >= 0.5:
        return "hindi_devanagari"
    words = [w.lower() for w in LATIN_WORD.findall(cleaned)]
    if all(w in NEUTRAL for w in words):  # also true when no word is left
        return None
    hits = sum(1 for w in words if w in HINDI_LATIN)
    if hits >= 2 or (hits == 1 and len(words) <= 4):
        return "hinglish_latin"
    return "english"


def reply_language(customer_messages: list[str]) -> str:
    """The reply language for the latest message, falling back on earlier ones (step 2)."""
    decided = DEFAULT
    for text in customer_messages:
        language = classify(text)
        if language is not None:
            decided = language
    return decided


INSTRUCTION = {
    "english": "Reply in English.",
    "hindi_devanagari": "Reply in Hindi, written in Devanagari script.",
    "hinglish_latin": "Reply in Hinglish: Hindi mixed with English, written in Latin letters, the way the customer writes.",
}
