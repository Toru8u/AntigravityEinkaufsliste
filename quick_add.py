from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from categorizer import normalize_item_name
from emoji_enricher import add_product_emoji, get_product_emoji, has_emoji


@dataclass(frozen=True)
class QuickAddItem:
    name: str
    emoji: str = ""
    emoji_only: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "emoji": self.emoji,
            "emoji_only": self.emoji_only,
        }

    @classmethod
    def from_dict(cls, data: Any) -> QuickAddItem | None:
        if not isinstance(data, dict):
            return None
        raw_name = data.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            return None
        raw_emoji = data.get("emoji", "")
        emoji = raw_emoji.strip() if isinstance(raw_emoji, str) else ""
        emoji_only = bool(data.get("emoji_only", False))
        return cls(name=raw_name.strip(), emoji=emoji, emoji_only=emoji_only)


DEFAULT_QUICK_ADD_ITEMS: tuple[QuickAddItem, ...] = (
    QuickAddItem("Milch", "🥛", emoji_only=True),
    QuickAddItem("Eier", "🥚", emoji_only=True),
    QuickAddItem("Brot", "🍞", emoji_only=True),
    QuickAddItem("Butter", "🧈", emoji_only=True),
    QuickAddItem("Banane", "🍌", emoji_only=True),
    QuickAddItem("Tomaten", "🍅", emoji_only=True),
    QuickAddItem("Gurke", "🥒", emoji_only=True),
    QuickAddItem("Karotten", "🥕", emoji_only=True),
    QuickAddItem("Zwiebeln", "🧅", emoji_only=True),
    QuickAddItem("Knoblauch", "🧄", emoji_only=True),
    QuickAddItem("Scheibenkäse", "🧀", emoji_only=False),
    QuickAddItem("Streukäse", "🧀", emoji_only=False),
    QuickAddItem("Frischkäse", "🧀", emoji_only=False),
    QuickAddItem("Joghurt", "", emoji_only=False),
    QuickAddItem("Quark", "", emoji_only=False),
    QuickAddItem("Sprudel", "💧", emoji_only=False),
)


COMMON_AUTOCOMPLETE_PRODUCTS: tuple[str, ...] = (
    "Apfel",
    "Avocado",
    "Baguette",
    "Banane",
    "Basilikum",
    "Bier",
    "Birne",
    "Blumenkohl",
    "Bohnen",
    "Bratwurst",
    "Brezel",
    "Brokkoli",
    "Brot",
    "Brötchen",
    "Butter",
    "Champignons",
    "Cola",
    "Croissant",
    "Dosentomaten",
    "Eier",
    "Erdbeeren",
    "Feta",
    "Fischstäbchen",
    "Frischkäse",
    "Gurke",
    "Hackfleisch",
    "Haferflocken",
    "Hafermilch",
    "Hähnchenbrust",
    "Honig",
    "Ingwer",
    "Joghurt",
    "Kaffee",
    "Karotten",
    "Kartoffeln",
    "Ketchup",
    "Knoblauch",
    "Kokosmilch",
    "Kräuterbutter",
    "Küchenrolle",
    "Lachs",
    "Magerquark",
    "Mais",
    "Mandarinen",
    "Mehl",
    "Milch",
    "Mozzarella",
    "Müsli",
    "Nudeln",
    "Oliven",
    "Olivenöl",
    "Orangen",
    "Paprika",
    "Parmesan",
    "Passierte Tomaten",
    "Pesto",
    "Pilze",
    "Pizza",
    "Pommes",
    "Quark",
    "Reis",
    "Rucola",
    "Sahne",
    "Salami",
    "Salat",
    "Salz",
    "Scheibenkäse",
    "Schinken",
    "Schokolade",
    "Seife",
    "Senf",
    "Skyr",
    "Spaghetti",
    "Spinat",
    "Sprudel",
    "Spültabs",
    "Streukäse",
    "Tee",
    "Toastbrot",
    "Toilettenpapier",
    "Tomaten",
    "Tomatenmark",
    "Vollkornbrot",
    "Wasser",
    "Weintrauben",
    "Zahnpasta",
    "Zitrone",
    "Zucchini",
    "Zucker",
    "Zwiebeln",
)


def normalize_quick_add_items(raw_items: Any) -> list[QuickAddItem]:
    """Parse persisted quick-add entries, deduplicated by normalized product name."""
    if raw_items is None or not isinstance(raw_items, list):
        return list(DEFAULT_QUICK_ADD_ITEMS)

    result: list[QuickAddItem] = []
    seen: set[str] = set()
    for entry in raw_items:
        item = QuickAddItem.from_dict(entry)
        if item is None:
            continue
        key = normalize_item_name(item.name)
        if key not in seen:
            result.append(item)
            seen.add(key)
    return result


def build_custom_emoji_map(items: Iterable[QuickAddItem]) -> dict[str, str]:
    """Build normalized name -> emoji map from quick-add entries with explicit emojis."""
    custom: dict[str, str] = {}
    for item in items:
        emoji = item.emoji.strip()
        if emoji:
            key = normalize_item_name(item.name)
            if key:
                custom[key] = emoji
    return custom


def resolve_item_emoji(
    item: QuickAddItem,
    custom_emojis: Mapping[str, str] | None = None,
) -> str | None:
    """Resolve explicit item emoji first, falling back to emoji_enricher rules."""
    explicit = item.emoji.strip()
    if explicit:
        return explicit
    return get_product_emoji(item.name, custom_emojis=custom_emojis)


def chip_label(
    item: QuickAddItem,
    custom_emojis: Mapping[str, str] | None = None,
) -> str:
    """Return compact label for the quick-add bar (emoji only or short word)."""
    if item.emoji_only:
        emoji = resolve_item_emoji(item, custom_emojis=custom_emojis)
        if emoji:
            return emoji
    return item.name


def format_item_for_list(
    item: QuickAddItem,
    custom_emojis: Mapping[str, str] | None = None,
) -> str:
    """Return full 'name + emoji' text for inserting onto the Todoist shopping list."""
    name = item.name.strip()
    if not name or has_emoji(name):
        return name
    emoji = resolve_item_emoji(item, custom_emojis=custom_emojis)
    if emoji:
        return f"{name} {emoji}"
    return name


def get_autocomplete_suggestions(
    query: str,
    quick_add_items: Iterable[QuickAddItem],
    existing_task_contents: Iterable[str] = (),
    custom_emojis: Mapping[str, str] | None = None,
    limit: int = 6,
) -> list[str]:
    """Return ranked, emoji-enriched autocomplete suggestions for a partial input query."""
    cleaned_query = query.strip().lower()
    if not cleaned_query or limit <= 0:
        return []

    existing_normalized = {normalize_item_name(c) for c in existing_task_contents}
    candidates: list[tuple[str, QuickAddItem | None]] = []
    seen: set[str] = set()

    for fav in quick_add_items:
        norm = normalize_item_name(fav.name)
        if norm and norm not in seen:
            candidates.append((fav.name, fav))
            seen.add(norm)

    for product in COMMON_AUTOCOMPLETE_PRODUCTS:
        norm = normalize_item_name(product)
        if norm and norm not in seen:
            candidates.append((product, None))
            seen.add(norm)

    scored: list[tuple[tuple[int, int, int, str], str]] = []
    for name, fav in candidates:
        name_lower = name.lower()
        if cleaned_query not in name_lower:
            continue
        norm = normalize_item_name(name)
        already_on_list = 1 if norm in existing_normalized else 0
        not_prefix = 0 if name_lower.startswith(cleaned_query) else 1
        not_favorite = 0 if fav is not None else 1
        formatted = (
            format_item_for_list(fav, custom_emojis=custom_emojis)
            if fav is not None
            else add_product_emoji(name, custom_emojis=custom_emojis)
        )
        scored.append(((already_on_list, not_prefix, not_favorite, name_lower), formatted))

    scored.sort(key=lambda entry: entry[0])
    return [formatted for _, formatted in scored[:limit]]
