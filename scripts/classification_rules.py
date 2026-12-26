"""Small, deterministic topic rules for the PikaNews collector.

No network calls, model downloads, paid APIs or runtime model dependencies.
Publisher identity is deliberately not treated as article-topic evidence.
"""

import re
from typing import Dict, Iterable, Tuple


TOPIC_RULES: Dict[str, Tuple[str, ...]] = {
    "politics": (
        "election", "parliament", "congress", "senate", "prime minister",
        "president", "government", "cabinet", "minister", "opposition",
        "political party", "campaign", "vote", "voting", "un security council",
        "united nations", "diplomacy", "sanctions", "ceasefire", "summit",
    ),
    "science": (
        "scientist", "scientists", "researchers", "research study", "study finds",
        "nasa", "space agency", "astronomy", "exoplanet", "quantum",
        "particle physics", "archaeology", "fossil", "scientific discovery", "astronomical discovery", "archaeological discovery",
    ),
    "health": (
        "health", "healthcare", "hospital", "doctor", "doctors", "patient",
        "patients", "disease", "outbreak", "vaccine", "vaccination",
        "world health organization", "clinical trial", "medicine", "medical",
    ),
    "climate": (
        "climate", "global warming", "emissions", "carbon", "renewable energy",
        "wildfire", "heatwave", "flood", "flooding", "drought", "biodiversity",
        "environment", "pollution",
    ),
    "technology": (
        "technology", "tech", "artificial intelligence", "ai", "software",
        "cybersecurity", "smartphone", "chip", "semiconductor", "robotics",
        "google", "microsoft", "apple", "samsung", "open source",
    ),
    "business": (
        "business", "economy", "economic", "central bank", "interest rate",
        "inflation", "stock market", "shares", "earnings", "revenue",
        "investment", "investor", "trade deal", "company", "startup",
        "bank", "finance", "currency", "bitcoin", "bitcoin network", "cryptocurrency", "crypto market", "digital asset", "rate hikes", "institutional demand",
    ),
    "sports": (
        "sports", "football", "soccer", "cricket", "basketball", "tennis",
        "champions league", "premier league", "world cup", "olympics",
        "formula 1", "grand prix", "match", "tournament", "athlete", "ball knowledge",
    ),
    "gaming": (
        "video game", "video games", "gaming", "playstation", "xbox",
        "nintendo", "switch game", "steam", "esports", "game release",
        "game update", "gta", "minecraft", "fortnite", "forza", "forza horizon", "horizon 6",
    ),
    "bollywood": (
        "bollywood", "hindi cinema", "hindi film", "indian film industry",
    ),
    "hollywood": (
        "hollywood", "oscars", "academy awards", "emmy awards",
    ),
    "entertainment": (
        "entertainment", "movie", "film", "actor", "actress", "celebrity",
        "tv series", "tv show", "television", "streaming", "netflix", "album", "concert",
        "music", "box office", "film festival", "book", "books", "novel", "novels",
        "comic", "comics", "comic strip", "documentary", "director", "casting",
        "cast", "studio", "studios", "episode", "season", "series", "show",
    ),
}

_TITLE_WEIGHT = 5
_SUMMARY_WEIGHT = 1
_SOURCE_CATEGORY_WEIGHT = 1


def _normalise(value: object) -> str:
    text = str(value or "").casefold()
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return " " + " ".join(text.split()) + " "


def _phrase_hits(text: str, phrases: Iterable[str]) -> int:
    return sum(1 for phrase in phrases if " " + phrase.strip().casefold() + " " in text)


def classify_article(
    title: str,
    description: str = "",
    source_name: str = "",
    source_category: str = "",
    source_url: str = "",
) -> str:
    """Choose a topic from article text; source metadata is only a weak fallback."""
    title_text = _normalise(title)
    summary_text = _normalise(description)
    if not title_text.strip():
        fallback = str(source_category or "").strip().casefold()
        return fallback if fallback in TOPIC_RULES else "world"

    scores = {}
    for category, phrases in TOPIC_RULES.items():
        title_hits = _phrase_hits(title_text, phrases)
        summary_hits = _phrase_hits(summary_text, phrases)
        score = title_hits * _TITLE_WEIGHT + summary_hits * _SUMMARY_WEIGHT
        if category == str(source_category or "").strip().casefold() and (title_hits or summary_hits):
            score += _SOURCE_CATEGORY_WEIGHT
        if score:
            scores[category] = (score, title_hits, summary_hits)

    if scores:
        return sorted(
            scores,
            key=lambda category: (
                -scores[category][1],
                -scores[category][0],
                category,
            ),
        )[0]

    fallback = str(source_category or "").strip().casefold()
    if fallback == "gaming":
        # A publisher feed may mix games with TV, books, comics and culture.
        # Do not let a generic headline inherit Gaming without explicit game evidence.
        gaming_evidence = (
            _phrase_hits(title_text, TOPIC_RULES["gaming"])
            + _phrase_hits(summary_text, TOPIC_RULES["gaming"])
        )
        if not gaming_evidence:
            return "world"
    return fallback if fallback in TOPIC_RULES else "world"
