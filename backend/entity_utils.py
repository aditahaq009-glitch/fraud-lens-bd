"""Pure helper functions for ScamEntity indexing and search.

No database code lives here, so these functions are easy to test.
"""

import re
from difflib import SequenceMatcher
from typing import List, Optional, Tuple

NUMBER_RE = re.compile(r"\+?\d{6,}")
DOMAIN_RE = re.compile(
    r"^(https?://)?(www\.)?([a-z0-9-]+\.)+[a-z]{2,}(:\d+)?([/?#].*)?$"
)

# Lines written by the Product vs Reality page inside the report description
SELLER_PATTERNS = [
    re.compile(r"^Seller payment number:\s*(.+)$", re.MULTILINE),
    re.compile(r"^Seller page link:\s*(.+)$", re.MULTILINE),
    re.compile(r"^Seller / page:\s*(.+)$", re.MULTILINE),
]

FUZZY_DOMAIN = 0.80
FUZZY_NAME = 0.75


def normalize(value: Optional[str]) -> str:
    """Lowercase and trim text.

    Phone numbers are cleaned too: spaces, dashes and brackets are removed,
    and +880... / 880... is turned into 0..., so these all match:
    01700000000, 017-0000 0000, +8801700000000
    """
    if not value:
        return ""

    text = value.strip().lower()
    compact = re.sub(r"[\s\-()]", "", text)

    if NUMBER_RE.fullmatch(compact):
        digits = compact.lstrip("+")
        if digits.startswith("880"):
            digits = "0" + digits[3:]
        return digits

    return text


def normalize_domain(value: str) -> str:
    text = value.strip().lower()
    text = re.sub(r"^https?://", "", text)
    text = re.sub(r"^www\.", "", text)
    text = re.split(r"[/?#]", text)[0]
    text = text.split(":")[0]
    return text.strip(".")


def normalize_name(value: str) -> str:
    text = value.strip().lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def classify_entity(value: str) -> str:
    """Return 'number', 'domain' or 'name'."""
    text = value.strip().lower()
    compact = re.sub(r"[\s\-()]", "", text)

    if NUMBER_RE.fullmatch(compact):
        return "number"
    if " " not in text and DOMAIN_RE.match(text):
        return "domain"
    return "name"


def normalize_entity(value: str, entity_type: str) -> str:
    if entity_type == "number":
        return normalize(value)
    if entity_type == "domain":
        return normalize_domain(value)
    return normalize_name(value)


def extract_entities(
    identifier: Optional[str], description: Optional[str]
) -> List[Tuple[str, str, str]]:
    """Find searchable entities in one report.

    Returns a list of (entity_type, original_value, normalized_value)
    without duplicates.
    """
    candidates = []

    if identifier and identifier.strip():
        candidates.append(identifier.strip())

    for pattern in SELLER_PATTERNS:
        for found in pattern.findall(description or ""):
            if found.strip():
                candidates.append(found.strip())

    entities, seen = [], set()
    for raw in candidates:
        entity_type = classify_entity(raw)
        normalized = normalize_entity(raw, entity_type)
        key = (entity_type, normalized)
        if not normalized or key in seen:
            continue
        seen.add(key)
        entities.append((entity_type, raw, normalized))

    return entities


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def match_kind(
    raw_query: str,
    query_type: str,
    query_norm: str,
    entity_type: str,
    entity_norm: str,
) -> Optional[str]:
    """Decide how a search query matches one stored entity.

    Returns 'exact', 'partial', 'fuzzy' or None.
    """
    if query_type == "number":
        if entity_type != "number":
            return None
        if query_norm == entity_norm:
            return "exact"
        # Someone still typing a number (shorter than a full 11-digit number)
        if len(query_norm) < 11 and query_norm in entity_norm:
            return "partial"
        return None

    if query_type == "domain":
        if entity_type != "domain":
            return None
        if query_norm == entity_norm:
            return "exact"
        if query_norm in entity_norm or (
            len(entity_norm) >= 4 and entity_norm in query_norm
        ):
            return "partial"
        if similarity(query_norm, entity_norm) >= FUZZY_DOMAIN:
            return "fuzzy"
        return None

    # query_type == "name": compare with seller/page names and domains
    if entity_type == "number":
        return None

    if entity_type == "domain":
        lowered = raw_query.strip().lower()
        if len(lowered) >= 3 and lowered in entity_norm:
            return "partial"
        return None

    if query_norm == entity_norm:
        return "exact"
    if len(query_norm) >= 3 and query_norm in entity_norm:
        return "partial"
    if len(entity_norm) >= 4 and entity_norm in query_norm:
        return "partial"
    if similarity(query_norm, entity_norm) >= FUZZY_NAME:
        return "fuzzy"
    return None


MATCH_RANK = {"exact": 0, "partial": 1, "fuzzy": 2, "keyword": 3}