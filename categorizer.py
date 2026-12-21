from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Iterable, TypeVar

from emoji_enricher import strip_emojis

T = TypeVar("T")


@dataclass(frozen=True)
class Category:
    id: str
    label: str
    emoji: str
    rank: int

    @property
    def display(self) -> str:
        return f"{self.emoji} {self.label}"


CATEGORIES: dict[str, Category] = {
    "gemuese": Category("gemuese", "Obst & Gemüse", "🥦", 0),
    "kuehl": Category("kuehl", "Kühlregal", "🧀", 1),
    "fleisch": Category("fleisch", "Fleisch & Wurst", "🥩", 2),
    "brot": Category("brot", "Brot & Backwaren", "🥖", 3),
    "vorrat": Category("vorrat", "Vorrat & Konserven", "🍝", 4),
    "tiefkuehl": Category("tiefkuehl", "Tiefkühl", "🧊", 5),
    "getraenke": Category("getraenke", "Getränke", "🥤", 6),
    "snacks": Category("snacks", "Snacks & Kaffee", "🍫", 7),
    "haushalt": Category("haushalt", "Haushalt & Drogerie", "🧻", 8),
    "sonstiges": Category("sonstiges", "Sonstiges", "📦", 9),
}

DEFAULT_CATEGORY_ORDER: tuple[str, ...] = tuple(
    cat.id for cat in sorted(CATEGORIES.values(), key=lambda c: c.rank)
)


def normalize_category_order(order: Iterable[str] | None) -> list[str]:
    """Return a deduplicated list of all category IDs using a custom priority order."""
    result: list[str] = []
    seen: set[str] = set()
    if order is not None:
        for cat_id in order:
            if cat_id in CATEGORIES and cat_id not in seen:
                result.append(cat_id)
                seen.add(cat_id)
    for cat_id in DEFAULT_CATEGORY_ORDER:
        if cat_id not in seen:
            result.append(cat_id)
            seen.add(cat_id)
    return result


@dataclass(frozen=True)
class _Rule:
    category_id: str
    substrings: tuple[str, ...] = ()
    word_patterns: tuple[str, ...] = ()


# Tier 1: Specific compounds / prefixes checked before general category rules
# so e.g. "TK-Spinat" -> Tiefkühl (not Gemüse) and "Tomatenmark" -> Vorrat (not Gemüse).
_OVERRIDE_RULES: tuple[_Rule, ...] = (
    _Rule(
        "tiefkuehl",
        substrings=(
            "tiefkühl",
            "tiefkuehl",
            "fischstäbchen",
            "pommes",
            "kroketten",
            "speiseeis",
            "vanilleeis",
            "schokoeis",
            "stieleis",
            "eiswürfel",
            "blätterteig",
        ),
        word_patterns=(r"\btk\b", r"\btk-[a-zäöüß]+", r"\beis\b"),
    ),
    _Rule(
        "haushalt",
        substrings=(
            "backpapier",
            "küchenpapier",
            "küchenrolle",
            "toilettenpapier",
            "klopapier",
            "taschentücher",
            "feuchttücher",
            "teelicht",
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
            "zahnpasta",
            "zahnbürste",
            "handseife",
            "duschgel",
            "katzenfutter",
            "hundefutter",
            "katzenstreu",
        ),
    ),
    _Rule(
        "getraenke",
        substrings=(
            "schorle",
            "eistee",
            "hafermilch",
            "haferdrink",
            "mandelmilch",
            "mandeldrink",
            "sojamilch",
            "sojadrink",
            "mineralwasser",
            "limonade",
            "energydrink",
            "weißwein",
            "rotwein",
            "roséwein",
            "glühwein",
            "apfelwein",
            "weizenbier",
        ),
        word_patterns=(r"[a-zäöüß]*saft\b",),
    ),
    _Rule(
        "vorrat",
        substrings=(
            "kuvertüre",
            "kovertüre",
        ),
    ),
    _Rule(
        "snacks",
        substrings=(
            "kartoffelchips",
            "tortillachips",
            "nachos",
            "salzstangen",
            "schokolade",
            "gummibärchen",
            "nutella",
            "nussnougat",
            "erdnussbutter",
            "müsli",
            "cornflakes",
            "kaffee",
            "espresso",
            "cappuccino",
            "kakao",
        ),
    ),
    _Rule(
        "vorrat",
        substrings=(
            "tomatenmark",
            "dosentomaten",
            "passierte tomaten",
            "gehackte tomaten",
            "tomatensauce",
            "tomatensoße",
            "tomatensuppe",
            "kokosmilch",
            "kondensmilch",
            "milchreis",
            "apfelmus",
            "marmelade",
            "konfitüre",
            "zwieback",
            "gemüsebrühe",
            "hühnerbrühe",
            "rinderbrühe",
            "knoblauchpulver",
            "zwiebelpulver",
            "paprikapulver",
            "kräutersalz",
            "trockenhefe",
            "kartoffelpüree",
            "gewürzgurken",
            "cornichons",
            "olivenöl",
            "sonnenblumenöl",
            "rapsöl",
            "sesamöl",
            "kokosöl",
            "speiseöl",
            "ketchup",
            "mayonnaise",
            "pesto",
            "senf",
            "essig",
            "balsamico",
            "sojasauce",
            "sojasoße",
            "paniermehl",
            "semmelbrösel",
            "backpulver",
            "vanillezucker",
            "kidneybohnen",
            "kichererbsen",
            "dosenmais",
            "kürbiskerne",
            "pinienkerne",
            "leinsamen",
            "chiasamen",
        ),
    ),
    _Rule(
        "brot",
        substrings=(
            "knoblauchbaguette",
            "käsebrötchen",
            "milchbrötchen",
            "buttercroissant",
            "knäckebrot",
            "toastbrot",
            "vollkornbrot",
            "fladenbrot",
            "schwarzbrot",
            "mischbrot",
            "bauernbrot",
            "baguette",
            "ciabatta",
            "croissant",
            "laugenstange",
            "laugenbrezel",
            "brezel",
            "burger buns",
            "hefezopf",
        ),
        word_patterns=(r"[a-zäöüß]*kuchen\b",),
    ),
    _Rule(
        "kuehl",
        substrings=(
            "kräuterbutter",
            "knoblauchbutter",
            "fleischsalat",
            "kartoffelsalat",
            "nudelsalat",
            "heringssalat",
            "frischkäse",
            "hüttenkäse",
            "streichkäse",
            "schmelzkäse",
            "butterkäse",
            "buttermilch",
            "schlagsahne",
            "saure sahne",
            "kochsahne",
            "crème fraîche",
            "creme fraiche",
        ),
    ),
    _Rule(
        "fleisch",
        substrings=(
            "schweinefilet",
            "schweinefleisch",
            "schweineschnitzel",
            "schweinenacken",
            "rinderhack",
            "hackfleisch",
            "hähnchenbrust",
            "hähnchenfilet",
            "putenbrust",
            "putenschnitzel",
            "leberwurst",
            "teewurst",
            "mettwurst",
            "bratwurst",
            "currywurst",
            "bockwurst",
            "weißwurst",
            "räucherlachs",
        ),
    ),
    _Rule(
        "gemuese",
        substrings=(
            "weintrauben",
            "cocktailtomaten",
            "cherrytomaten",
            "rispentomaten",
            "frühlingszwiebel",
            "lauchzwiebel",
            "süßkartoffel",
            "eisbergsalat",
            "feldsalat",
            "kopfsalat",
            "rucola",
            "buschbohnen",
            "grüne bohnen",
            "zuckerschoten",
            "champignons",
        ),
    ),
)


# Tier 2: General category rules
_CATEGORY_RULES: tuple[_Rule, ...] = (
    _Rule(
        "gemuese",
        substrings=(
            "gurke",
            "zwiebel",
            "tomate",
            "paprika",
            "kartoffel",
            "karotte",
            "möhre",
            "möhren",
            "zucchini",
            "aubergine",
            "brokkoli",
            "blumenkohl",
            "rosenkohl",
            "rotkohl",
            "weißkohl",
            "spitzkohl",
            "chinakohl",
            "kohlrabi",
            "wirsing",
            "spinat",
            "salat",
            "radieschen",
            "sellerie",
            "fenchel",
            "porree",
            "knoblauch",
            "ingwer",
            "chili",
            "peperoni",
            "avocado",
            "kürbis",
            "spargel",
            "rote bete",
            "petersilie",
            "schnittlauch",
            "basilikum",
            "koriander",
            "minze",
            "dill",
            "rosmarin",
            "thymian",
            "pilz",
            "pfifferling",
            "apfel",
            "äpfel",
            "birne",
            "banane",
            "orange",
            "mandarine",
            "clementine",
            "zitrone",
            "limette",
            "grapefruit",
            "traube",
            "erdbeere",
            "himbeere",
            "blaubeere",
            "heidelbeere",
            "brombeere",
            "johannisbeere",
            "kirsche",
            "pflaume",
            "zwetschge",
            "pfirsich",
            "nektarine",
            "aprikose",
            "mango",
            "ananas",
            "melone",
            "kiwi",
            "granatapfel",
            "gemüse",
        ),
        word_patterns=(r"\blauch\b", r"\bobst\b", r"\bkohl\b", r"\bkräuter\b", r"\bmaiskolben\b"),
    ),
    _Rule(
        "kuehl",
        substrings=(
            "joghurt",
            "yogurt",
            "quark",
            "magerquark",
            "speisequark",
            "skyr",
            "kefir",
            "milch",
            "käse",
            "gouda",
            "emmentaler",
            "edamer",
            "camembert",
            "mozzarella",
            "parmesan",
            "feta",
            "hirtenkäse",
            "ricotta",
            "mascarpone",
            "cheddar",
            "butter",
            "margarine",
            "sahne",
            "schmand",
            "pudding",
            "milchschnitte",
            "tofu",
            "tempeh",
            "hummus",
            "tzatziki",
            "zaziki",
            "hefe",
            "frischei",
            "freilandei",
        ),
        word_patterns=(r"\bei\b", r"\beier\b", r"\bbio-?eier\b"),
    ),
    _Rule(
        "fleisch",
        substrings=(
            "fleisch",
            "wurst",
            "würstchen",
            "wiener",
            "salami",
            "schinken",
            "speck",
            "bacon",
            "aufschnitt",
            "mortadella",
            "lyoner",
            "hähnchen",
            "hühnchen",
            "pute",
            "ente",
            "rind",
            "schwein",
            "kalb",
            "lamm",
            "steak",
            "schnitzel",
            "frikadelle",
            "boulette",
            "geflügel",
            "lachs",
            "forelle",
            "garnele",
            "shrimp",
            "hering",
            "matjes",
            "kabeljau",
            "seelachs",
        ),
        word_patterns=(r"\bfisch\b", r"\bhack\b"),
    ),
    _Rule(
        "brot",
        substrings=(
            "brötchen",
            "semmel",
            "schrippe",
            "weck",
            "bagel",
            "tortilla",
            "wrap",
            "pita",
            "toast",
            "gebäck",
            "kuchen",
            "berliner",
            "donut",
            "muffin",
        ),
        word_patterns=(r"\bbrot\b", r"[a-zäöüß]+brot\b"),
    ),
    _Rule(
        "vorrat",
        substrings=(
            "nudel",
            "pasta",
            "spaghetti",
            "penne",
            "fusilli",
            "rigatoni",
            "tagliatelle",
            "lasagne",
            "gnocchi",
            "couscous",
            "bulgur",
            "quinoa",
            "haferflocken",
            "zucker",
            "honig",
            "ahornsirup",
            "agavendicksaft",
            "brühe",
            "gewürz",
            "pfeffer",
            "paprika edelsüß",
            "oregano",
            "zimt",
            "muskat",
            "curry",
            "speisestärke",
            "linsen",
            "bohnen",
            "erbsen",
            "thunfisch",
            "oliven",
            "antipasti",
            "kapern",
            "suppe",
            "eintopf",
            "soße",
            "sauce",
        ),
        word_patterns=(r"\breis\b", r"\bmehl\b", r"\bsalz\b", r"\böl\b", r"\bmais\b"),
    ),
    _Rule(
        "getraenke",
        substrings=(
            "wasser",
            "sprudel",
            "cola",
            "fanta",
            "sprite",
            "spezi",
            "sirup",
            "prosecco",
            "champagner",
            "fürst von metternich",
            "alkoholfrei",
        ),
        word_patterns=(r"\bbier\b", r"\bwein\b", r"\bsekt\b", r"\blimo\b", r"\bmate\b"),
    ),
    _Rule(
        "snacks",
        substrings=(
            "keks",
            "cracker",
            "praline",
            "bonbon",
            "lakritz",
            "popcorn",
            "studentenfutter",
            "sonnenblumenkerne",
            "erdnüsse",
            "cashew",
            "mandeln",
            "walnüsse",
            "haselnüsse",
            "pistazien",
            "riegel",
            "müsliriegel",
            "schokoriegel",
            "kitkat",
            "kit kat",
            "duplo",
            "knabber",
            "kräutertee",
            "schwarztee",
            "grüntee",
            "früchtetee",
            "kamillentee",
            "pfefferminztee",
        ),
        word_patterns=(r"\bchips\b", r"\bnüsse\b", r"\btee\b"),
    ),
    _Rule(
        "haushalt",
        substrings=(
            "reiniger",
            "putzmittel",
            "schwamm",
            "schwämme",
            "spüllappen",
            "lappen",
            "shampoo",
            "conditioner",
            "spülung",
            "rasierer",
            "rasierklingen",
            "wattestäbchen",
            "wattepads",
            "tampons",
            "binden",
            "windeln",
            "creme",
            "lotion",
            "sonnencreme",
            "deo",
            "parfüm",
            "kerze",
            "streichhölzer",
            "feuerzeug",
            "batterie",
            "glühbirne",
            "serviette",
        ),
        word_patterns=(r"\bseife\b", r"\bdeo\b", r"\btabs\b"),
    ),
)


_LEADING_QTY_RE = re.compile(
    r"^\s*\d+(?:[.,]\d+)?\s*(?:x|mal|st\.?|stück|pkg\.?|packung(?:en)?|pck\.?|becher|glas|gläser|dose(?:n)?|flasche(?:n)?|netz(?:e)?|bund|kg|g|mg|l|ml)?\b[\s:-]*",
    re.IGNORECASE,
)


def normalize_item_name(name: str) -> str:
    """Normalize a shopping item name for matching and sorting."""
    cleaned = strip_emojis(name).lower()
    text = cleaned
    while True:
        stripped = _LEADING_QTY_RE.sub("", text).strip()
        if stripped == text:
            break
        text = stripped
    return text or cleaned


def _matches_rule(text: str, rule: _Rule) -> bool:
    if any(sub in text for sub in rule.substrings):
        return True
    return any(re.search(pattern, text) for pattern in rule.word_patterns)


def categorize_item(name: str) -> Category:
    """Classify a grocery item into a supermarket category using deterministic rules."""
    raw_lower = strip_emojis(name).lower()
    normalized = normalize_item_name(name)

    for candidate in (normalized, raw_lower):
        for rule in _OVERRIDE_RULES:
            if _matches_rule(candidate, rule):
                return CATEGORIES[rule.category_id]

    for candidate in (normalized, raw_lower):
        for rule in _CATEGORY_RULES:
            if _matches_rule(candidate, rule):
                return CATEGORIES[rule.category_id]

    return CATEGORIES["sonstiges"]


def sort_tasks(
    tasks: Iterable[T],
    key: Callable[[T], str],
    category_order: Iterable[str] | None = None,
) -> list[T]:
    """Return tasks sorted by category priority order, then normalized item name."""
    rank_map = {
        cat_id: idx
        for idx, cat_id in enumerate(normalize_category_order(category_order))
    }
    return sorted(
        tasks,
        key=lambda item: (
            rank_map[categorize_item(key(item)).id],
            normalize_item_name(key(item)),
            strip_emojis(key(item)).lower(),
        ),
    )
