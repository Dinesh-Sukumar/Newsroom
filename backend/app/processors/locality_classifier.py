"""Dictionary-first locality resolution; aliases are hints, not official boundaries."""

from dataclasses import dataclass
import re
import unicodedata


@dataclass(frozen=True)
class LocalityMatch:
    locality: str
    zone: str
    matched_alias: str
    confidence: float


LOCALITIES = {
    "Whitefield": ("East Bengaluru", ("whitefield", "white field", "ವೈಟ್‌ಫೀಲ್ಡ್", "itpl", "hope farm")),
    "KR Puram": ("East Bengaluru", ("kr puram", "krishnarajapura", "ಕೃಷ್ಣರಾಜಪುರ")),
    "Mahadevapura": ("East Bengaluru", ("mahadevapura", "ಮಹದೇವಪುರ")),
    "Marathahalli": ("East Bengaluru", ("marathahalli", "ಮಾರತಹಳ್ಳಿ")),
    "HSR Layout": ("South Bengaluru", ("hsr layout", "hsr", "ಎಚ್‌ಎಸ್‌ಆರ್")),
    "Koramangala": ("South Bengaluru", ("koramangala", "ಕೋರಮಂಗಲ")),
    "Electronic City": ("South Bengaluru", ("electronic city", "ಎಲೆಕ್ಟ್ರಾನಿಕ್ ಸಿಟಿ")),
    "Jayanagar": ("South Bengaluru", ("jayanagar", "ಜಯನಗರ")),
    "JP Nagar": ("South Bengaluru", ("jp nagar", "ಜಯಪ್ರಕಾಶ್ ನಗರ")),
    "Yelahanka": ("North Bengaluru", ("yelahanka", "ಯಲಹಂಕ")),
    "Hebbal": ("North Bengaluru", ("hebbal", "ಹೆಬ್ಬಾಳ")),
    "Rajajinagar": ("West Bengaluru", ("rajajinagar", "ರಾಜಾಜಿನಗರ")),
    "Vijayanagar": ("West Bengaluru", ("vijayanagar", "ವಿಜಯನಗರ")),
    "Central Bengaluru": ("Central Bengaluru", ("central bengaluru", "ಮಧ್ಯ ಬೆಂಗಳೂರು")),
}


def classify(text: str) -> list[LocalityMatch]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    found = []
    for name, (zone, aliases) in LOCALITIES.items():
        matches = [
            a
            for a in aliases
            if re.search(r"(?<!\w)" + re.escape(a.casefold()) + r"(?!\w)", normalized)
        ]
        if matches:
            alias = max(matches, key=len)
            found.append(LocalityMatch(name, zone, alias, 0.95 if len(alias) > 4 else 0.78))
    return found
