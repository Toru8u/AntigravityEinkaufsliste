from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Mapping

EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55]")
_EMOJI_STRIP_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\uFE0F\u200D]")
_WHITESPACE_RE = re.compile(r"\s+")

_LEADING_QTY_RE = re.compile(
    r"^\s*\d+(?:[.,]\d+)?\s*(?:x|mal|st\.?|stück|pkg\.?|packung(?:en)?|pck\.?|becher|glas|gläser|dose(?:n)?|flasche(?:n)?|netz(?:e)?|bund|kg|g|mg|l|ml)?\b[\s:-]*",
    re.IGNORECASE,
)


def has_emoji(text: str) -> bool:
    """Return True if text already contains an emoji character."""
    return bool(EMOJI_RE.search(text))


def strip_emojis(text: str) -> str:
    """Remove emoji characters and normalize whitespace."""
    cleaned = _EMOJI_STRIP_RE.sub("", text)
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


@dataclass(frozen=True)
class _EmojiRule:
    emoji: str | None
    substrings: tuple[str, ...] = ()
    word_patterns: tuple[str, ...] = ()


# Tier 1: Compound overrides evaluated first. `emoji=None` blocks false-positive
# substring matches on processed/non-food compounds (e.g. "Kartoffelchips" vs "Kartoffel").
_EMOJI_OVERRIDE_RULES: tuple[_EmojiRule, ...] = (
    _EmojiRule(
        None,
        substrings=(
            "kartoffelchips",
            "tortillachips",
            "knoblauchpulver",
            "zwiebelpulver",
            "paprikapulver",
            "gemüsebrühe",
            "hühnerbrühe",
            "rinderbrühe",
            "apfelessig",
            "zwieback",
            "fleischsalat",
            "kartoffelsalat",
            "nudelsalat",
            "heringssalat",
            "kräutersalz",
            "backpapier",
            "alufolie",
            "frischhaltefolie",
            "müllbeutel",
            "gefrierbeutel",
            "spülmittel",
            "spültabs",
            "geschirrspül",
            "waschmittel",
            "weichspüler",
            "glasreiniger",
            "badreiniger",
            "allzweckreiniger",
            "sonnenblumenöl",
            "rapsöl",
            "sesamöl",
            "kokosöl",
            "speiseöl",
            "apfelmus",
            "marmelade",
            "konfitüre",
        ),
    ),
    _EmojiRule("🍠", substrings=("süßkartoffel",)),
    _EmojiRule(
        "🥫",
        substrings=(
            "tomatenmark",
            "dosentomaten",
            "passierte tomaten",
            "gehackte tomaten",
            "tomatensauce",
            "tomatensoße",
            "tomatensuppe",
        ),
    ),
    _EmojiRule("🧃", word_patterns=(r"[a-zäöüß]*saft\b",)),
    _EmojiRule("🥥", substrings=("kokosmilch",)),
    _EmojiRule(
        "🥛",
        substrings=(
            "hafermilch",
            "haferdrink",
            "mandelmilch",
            "mandeldrink",
            "sojamilch",
            "sojadrink",
        ),
    ),
    _EmojiRule("🥖", substrings=("knoblauchbaguette",)),
    _EmojiRule("🍞", substrings=("käsebrötchen", "milchbrötchen")),
    _EmojiRule("🥐", substrings=("buttercroissant", "croissant")),
    _EmojiRule("🧈", substrings=("kräuterbutter", "knoblauchbutter")),
    _EmojiRule("🥜", substrings=("erdnussbutter",)),
    _EmojiRule("🍚", substrings=("milchreis",)),
    _EmojiRule("🍟", substrings=("pommes",)),
    _EmojiRule("🍕", substrings=("tiefkühlpizza", "pizza")),
    _EmojiRule("🐟", substrings=("fischstäbchen",)),
    _EmojiRule("🧊", substrings=("eiswürfel",)),
    _EmojiRule("🥬", substrings=("eisbergsalat",)),
    _EmojiRule(
        "🍨",
        substrings=("speiseeis", "vanilleeis", "schokoeis", "stieleis"),
        word_patterns=(r"\beis\b",),
    ),
    _EmojiRule("🍰", word_patterns=(r"[a-zäöüß]*kuchen\b",)),
    _EmojiRule("🕯️", substrings=("teelicht", "kerze")),
    _EmojiRule("🍇", substrings=("weintrauben",)),
    _EmojiRule(
        "🥩",
        substrings=("schweinefilet", "schweinefleisch", "schweineschnitzel", "schweinenacken"),
    ),
    _EmojiRule("🫒", substrings=("olivenöl",)),
    _EmojiRule("🥒", substrings=("gewürzgurken", "cornichons")),
)


_PRODUCT_EMOJI_RULES: tuple[_EmojiRule, ...] = (
    # Obst & Gemüse
    _EmojiRule("🥦", substrings=("brokkoli",)),
    _EmojiRule("🥕", substrings=("karotte", "möhre", "möhren")),
    _EmojiRule("🥒", substrings=("gurke",)),
    _EmojiRule("🧅", substrings=("zwiebel", "frühlingszwiebel", "lauchzwiebel")),
    _EmojiRule("🧄", substrings=("knoblauch",)),
    _EmojiRule("🍅", substrings=("tomate", "cocktailtomaten", "cherrytomaten", "rispentomaten")),
    _EmojiRule("🫑", substrings=("paprika",)),
    _EmojiRule("🌶️", substrings=("chili", "peperoni")),
    _EmojiRule("🥔", substrings=("kartoffel",)),
    _EmojiRule(
        "🥬",
        substrings=(
            "salat",
            "feldsalat",
            "kopfsalat",
            "rucola",
            "spinat",
            "wirsing",
            "chinakohl",
            "spitzkohl",
            "weißkohl",
            "rotkohl",
            "blumenkohl",
            "rosenkohl",
            "kohlrabi",
        ),
        word_patterns=(r"\bkohl\b",),
    ),
    _EmojiRule("🍆", substrings=("aubergine",)),
    _EmojiRule("🥑", substrings=("avocado",)),
    _EmojiRule("🎃", substrings=("kürbis",)),
    _EmojiRule("🍄", substrings=("pilz", "champignons", "pfifferling")),
    _EmojiRule("🫚", substrings=("ingwer",)),
    _EmojiRule("🌽", substrings=("maiskolben",), word_patterns=(r"\bmais\b",)),
    _EmojiRule("🫛", substrings=("erbsen", "zuckerschoten")),
    _EmojiRule("🫘", substrings=("bohnen", "kidneybohnen")),
    _EmojiRule("🫒", substrings=("oliven", "antipasti")),
    _EmojiRule("🍎", substrings=("apfel", "äpfel")),
    _EmojiRule("🍐", substrings=("birne",)),
    _EmojiRule("🍌", substrings=("banane",)),
    _EmojiRule("🍊", substrings=("orange", "mandarine", "clementine")),
    _EmojiRule("🍋", substrings=("zitrone",)),
    _EmojiRule("🍓", substrings=("erdbeere",)),
    _EmojiRule("🫐", substrings=("blaubeere", "heidelbeere")),
    _EmojiRule("🍒", substrings=("kirsche",)),
    _EmojiRule("🍑", substrings=("pfirsich", "nektarine", "aprikose")),
    _EmojiRule("🥭", substrings=("mango",)),
    _EmojiRule("🍍", substrings=("ananas",)),
    _EmojiRule("🍉", substrings=("melone", "wassermelone")),
    _EmojiRule("🥝", substrings=("kiwi",)),
    _EmojiRule("🍇", substrings=("traube",)),
    _EmojiRule(
        "🌿",
        substrings=(
            "petersilie",
            "basilikum",
            "schnittlauch",
            "koriander",
            "minze",
            "dill",
            "rosmarin",
            "thymian",
        ),
        word_patterns=(r"\bkräuter\b",),
    ),
    # Kühlregal
    _EmojiRule(
        "🧀",
        substrings=(
            "käse",
            "gouda",
            "emmentaler",
            "edamer",
            "camembert",
            "mozzarella",
            "parmesan",
            "feta",
            "cheddar",
            "ricotta",
            "frischkäse",
            "hirtenkäse",
        ),
    ),
    _EmojiRule("🥛", substrings=("milch", "buttermilch")),
    _EmojiRule("🧈", substrings=("butter", "margarine")),
    _EmojiRule(
        "🥚",
        substrings=("frischei", "freilandei"),
        word_patterns=(r"\bei\b", r"\beier\b", r"\bbio-?eier\b"),
    ),
    _EmojiRule("🍮", substrings=("pudding",)),
    # Fleisch, Wurst & Fisch
    _EmojiRule("🍗", substrings=("hähnchen", "hühnchen", "pute", "geflügel", "ente")),
    _EmojiRule("🥓", substrings=("bacon", "speck")),
    _EmojiRule(
        "🌭",
        substrings=("würstchen", "bratwurst", "bockwurst", "weißwurst", "currywurst", "wiener"),
    ),
    _EmojiRule(
        "🥩",
        substrings=("steak", "fleisch", "hackfleisch", "rinderhack", "schnitzel", "rind", "schwein", "kalb", "lamm"),
        word_patterns=(r"\bhack\b",),
    ),
    _EmojiRule(
        "🐟",
        substrings=("lachs", "räucherlachs", "forelle", "hering", "matjes", "kabeljau", "seelachs", "thunfisch"),
        word_patterns=(r"\bfisch\b",),
    ),
    _EmojiRule("🦐", substrings=("garnele", "shrimp")),
    # Brot & Backwaren
    _EmojiRule("🥖", substrings=("baguette", "ciabatta")),
    _EmojiRule("🥨", substrings=("brezel", "laugenbrezel", "laugenstange")),
    _EmojiRule("🥯", substrings=("bagel",)),
    _EmojiRule("🍩", substrings=("donut",)),
    _EmojiRule("🧁", substrings=("muffin",)),
    _EmojiRule("🫓", substrings=("tortilla", "wrap", "pita", "fladenbrot")),
    _EmojiRule(
        "🍞",
        substrings=("toast", "brötchen", "semmel", "schrippe", "weck"),
        word_patterns=(r"\bbrot\b", r"[a-zäöüß]+brot\b"),
    ),
    # Vorrat
    _EmojiRule(
        "🍝",
        substrings=("nudel", "pasta", "spaghetti", "penne", "fusilli", "rigatoni", "tagliatelle", "lasagne", "gnocchi"),
    ),
    _EmojiRule("🍚", word_patterns=(r"\breis\b",)),
    _EmojiRule("🍯", substrings=("honig",)),
    _EmojiRule("🧂", word_patterns=(r"\bsalz\b",)),
    _EmojiRule("🍲", substrings=("suppe", "eintopf")),
    _EmojiRule("🌻", substrings=("sonnenblumenkerne",)),
    # Getränke
    _EmojiRule("💧", substrings=("wasser", "mineralwasser", "sprudel")),
    _EmojiRule("🍺", substrings=("weizenbier",), word_patterns=(r"\bbier\b",)),
    _EmojiRule(
        "🍷",
        substrings=("rotwein", "weißwein", "roséwein", "glühwein"),
        word_patterns=(r"\bwein\b",),
    ),
    _EmojiRule(
        "🥂",
        substrings=("prosecco", "champagner", "fürst von metternich"),
        word_patterns=(r"\bsekt\b",),
    ),
    _EmojiRule(
        "🥤",
        substrings=("cola", "fanta", "sprite", "spezi", "limonade", "schorle", "eistee", "energydrink"),
        word_patterns=(r"\blimo\b", r"\bmate\b"),
    ),
    # Snacks & Kaffee
    _EmojiRule(
        "🍫",
        substrings=(
            "schokolade",
            "schokoriegel",
            "praline",
            "kitkat",
            "kit kat",
            "duplo",
            "kuvertüre",
            "kovertüre",
        ),
    ),
    _EmojiRule("🍪", substrings=("keks",)),
    _EmojiRule("🍿", substrings=("popcorn",)),
    _EmojiRule("🍬", substrings=("bonbon", "gummibärchen", "lakritz")),
    _EmojiRule("☕", substrings=("kaffee", "espresso", "cappuccino")),
    _EmojiRule(
        "🍵",
        substrings=("kräutertee", "schwarztee", "grüntee", "früchtetee", "kamillentee", "pfefferminztee"),
        word_patterns=(r"\btee\b",),
    ),
    _EmojiRule(
        "🥜",
        substrings=("erdnüsse", "walnüsse", "haselnüsse", "cashew", "pistazien", "mandeln"),
        word_patterns=(r"\bnüsse\b",),
    ),
    # Haushalt & Drogerie
    _EmojiRule("🧻", substrings=("toilettenpapier", "klopapier", "küchenrolle")),
    _EmojiRule("🧼", substrings=("handseife",), word_patterns=(r"\bseife\b",)),
    _EmojiRule("🧽", substrings=("schwamm", "schwämme")),
    _EmojiRule("🪥", substrings=("zahnbürste", "zahnpasta")),
    _EmojiRule("🔋", substrings=("batterie",)),
    _EmojiRule("💡", substrings=("glühbirne",)),
)


def _matches_rule(text: str, rule: _EmojiRule) -> bool:
    if any(sub in text for sub in rule.substrings):
        return True
    return any(re.search(pattern, text) for pattern in rule.word_patterns)


def _normalize_for_lookup(name: str) -> tuple[str, str]:
    raw_lower = strip_emojis(name).lower()
    normalized = _LEADING_QTY_RE.sub("", raw_lower).strip() or raw_lower
    return normalized, raw_lower


def _match_custom_emoji(
    normalized: str,
    raw_lower: str,
    custom_emojis: Mapping[str, str] | None,
) -> str | None:
    if not custom_emojis:
        return None

    cleaned_map: dict[str, str] = {}
    for key, value in custom_emojis.items():
        clean_key = strip_emojis(key).lower().strip()
        clean_val = value.strip()
        if clean_key and clean_val:
            cleaned_map[clean_key] = clean_val

    for candidate in (normalized, raw_lower):
        if candidate in cleaned_map:
            return cleaned_map[candidate]

    for key in sorted(cleaned_map, key=len, reverse=True):
        if len(key) >= 3 and key in normalized:
            return cleaned_map[key]

    return None


def get_product_emoji(
    name: str,
    custom_emojis: Mapping[str, str] | None = None,
) -> str | None:
    """Return a fitting Unicode emoji for a German grocery item, or None."""
    normalized, raw_lower = _normalize_for_lookup(name)
    if not raw_lower:
        return None

    custom_match = _match_custom_emoji(normalized, raw_lower, custom_emojis)
    if custom_match is not None:
        return custom_match

    for candidate in (normalized, raw_lower):
        for rule in _EMOJI_OVERRIDE_RULES:
            if _matches_rule(candidate, rule):
                return rule.emoji

    for candidate in (normalized, raw_lower):
        for rule in _PRODUCT_EMOJI_RULES:
            if _matches_rule(candidate, rule):
                return rule.emoji

    return None


def add_product_emoji(
    name: str,
    custom_emojis: Mapping[str, str] | None = None,
) -> str:
    """Append a fitting product emoji if the item text does not already contain an emoji."""
    stripped = name.strip()
    if not stripped or has_emoji(stripped):
        return stripped

    emoji = get_product_emoji(stripped, custom_emojis=custom_emojis)
    if emoji:
        return f"{stripped} {emoji}"
    return stripped
