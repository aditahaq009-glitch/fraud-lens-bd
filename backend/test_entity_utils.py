"""Tests for entity normalization, extraction and matching.

Run from the backend folder:
    python -m pytest -v
"""

from entity_utils import (
    classify_entity,
    extract_entities,
    match_kind,
    normalize,
    normalize_entity,
)


# ---------- normalize / classify ----------

def test_phone_formats_normalize_to_same_value():
    assert normalize("01700000000") == "01700000000"
    assert normalize("017-0000 0000") == "01700000000"
    assert normalize("+8801700000000") == "01700000000"


def test_text_is_lowercased_and_trimmed():
    assert normalize("  Fake-Lottery.COM ") == "fake-lottery.com"


def test_empty_values():
    assert normalize("") == ""
    assert normalize(None) == ""


def test_classify_entity_types():
    assert classify_entity("017-1111 2222") == "number"
    assert classify_entity("+8801711112222") == "number"
    assert classify_entity("https://www.Fake-Lottery.com/win") == "domain"
    assert classify_entity("fake-lottery.com") == "domain"
    assert classify_entity("Trendy Gadgets BD") == "name"
    assert classify_entity("bkash") == "name"
    assert classify_entity("3.14") == "name"


def test_domain_normalization_removes_scheme_www_and_path():
    value = "https://www.Fake-Lottery.com/win?id=1"
    assert normalize_entity(value, "domain") == "fake-lottery.com"


def test_name_normalization_removes_punctuation_and_extra_spaces():
    assert normalize_entity("  Trendy   Gadgets, BD! ", "name") == "trendy gadgets bd"


# ---------- extract_entities ----------

def test_extract_from_identifier_only():
    found = extract_entities("017-1111 2222", "Some description")
    assert found == [("number", "017-1111 2222", "01711112222")]


def test_extract_from_product_report_description():
    description = (
        "Product vs Reality report.\n"
        "Product: Earbuds\n"
        "Seller / page: Trendy Gadgets BD\n"
        "Seller page link: https://www.trendy-gadgets.com/shop\n"
        "Seller payment number: 01911-222333\n"
        "Advertised: Original\n"
        "Delivered: Fake"
    )
    found = extract_entities("01911-222333", description)
    types = sorted(item[0] for item in found)
    assert types == ["domain", "name", "number"]  # number is not duplicated
    assert ("domain", "https://www.trendy-gadgets.com/shop", "trendy-gadgets.com") in found


def test_extract_with_nothing_returns_empty_list():
    assert extract_entities(None, "Plain text without seller lines") == []


# ---------- match_kind ----------

def test_number_exact_match_ignores_format():
    q = normalize_entity("+8801711112222", "number")
    assert match_kind("+8801711112222", "number", q, "number", "01711112222") == "exact"


def test_number_partial_only_when_query_is_short():
    assert match_kind("0171", "number", "0171", "number", "01711112222") == "partial"
    # a full-length wrong number must not match
    assert match_kind("01711112223", "number", "01711112223", "number", "01711112222") is None


def test_number_never_matches_names_or_domains():
    assert match_kind("0171", "number", "0171", "name", "0171 shop") is None


def test_domain_fuzzy_catches_typos():
    result = match_kind("fake-lotery.com", "domain", "fake-lotery.com", "domain", "fake-lottery.com")
    assert result == "fuzzy"


def test_domain_unrelated_does_not_match():
    assert match_kind("google.com", "domain", "google.com", "domain", "fake-lottery.com") is None


def test_name_fuzzy_and_partial():
    assert match_kind("Trendy Gadget BD", "name", "trendy gadget bd", "name", "trendy gadgets bd") == "fuzzy"
    assert match_kind("trendy", "name", "trendy", "name", "trendy gadgets bd") == "partial"


def test_name_query_can_find_domain_by_keyword():
    assert match_kind("lottery", "name", "lottery", "domain", "fake-lottery.com") == "partial"