"""Read-only access to the central Uzbek-English terminology catalog.

This module deliberately provides lookup helpers only. It does not rewrite
scientific data, identifiers, formulas, coordinates, units, or report text.
"""
import json
from pathlib import Path
from threading import RLock


_DEFAULT_CATALOG_PATH = Path(__file__).resolve().with_name("terms.json")
_CACHE = {}
_CACHE_LOCK = RLock()


def _read_catalog(path=None, force_reload=False):
    catalog_path = Path(path).expanduser().resolve() if path else _DEFAULT_CATALOG_PATH
    stat = catalog_path.stat()
    cache_key = str(catalog_path)
    signature = (stat.st_mtime_ns, stat.st_size)

    with _CACHE_LOCK:
        cached = _CACHE.get(cache_key)
        if not force_reload and cached and cached[0] == signature:
            return cached[1], cached[2]

        with catalog_path.open("r", encoding="utf-8") as catalog_file:
            catalog = json.load(catalog_file)

        if not isinstance(catalog, dict):
            raise ValueError("Terminology catalog root must be a JSON object.")
        if catalog.get("language_pair") != ["uz", "en"]:
            raise ValueError("Terminology catalog must declare language_pair ['uz', 'en'].")

        terms = catalog.get("terms")
        if not isinstance(terms, list):
            raise ValueError("Terminology catalog 'terms' must be a list.")

        term_index = {}
        for term in terms:
            if not isinstance(term, dict):
                raise ValueError("Every terminology entry must be a JSON object.")
            term_id = term.get("term_id")
            if not isinstance(term_id, str) or not term_id.strip():
                raise ValueError("Every terminology entry must have a non-empty term_id.")
            if term_id in term_index:
                raise ValueError("Duplicate terminology term_id: {}".format(term_id))
            term_index[term_id] = term

        _CACHE[cache_key] = (signature, catalog, term_index)
        return catalog, term_index


def load_catalog(path=None, force_reload=False):
    """Return the parsed catalog. The catalog is cached until its file changes."""
    catalog, _ = _read_catalog(path=path, force_reload=force_reload)
    return catalog


def get_term(term_id, approved_only=True, path=None):
    """Return one term, or None when missing or not approved."""
    if not isinstance(term_id, str) or not term_id.strip():
        return None
    _, term_index = _read_catalog(path=path)
    term = term_index.get(term_id)
    if term is None:
        return None
    if approved_only and term.get("status") != "approved":
        return None
    return term


def translate(term_id, language, approved_only=True, path=None):
    """Return the preferred label in 'uz' or 'en'; never guesses unknown terms."""
    if language not in ("uz", "en"):
        raise ValueError("language must be 'uz' or 'en'.")
    term = get_term(term_id, approved_only=approved_only, path=path)
    if term is None:
        return None
    preferred = term.get("preferred")
    if not isinstance(preferred, dict):
        return None
    value = preferred.get(language)
    return value if isinstance(value, str) and value else None


def get_definition(term_id, language, approved_only=True, path=None):
    """Return the approved term definition for the requested language."""
    if language not in ("uz", "en"):
        raise ValueError("language must be 'uz' or 'en'.")
    term = get_term(term_id, approved_only=approved_only, path=path)
    if term is None:
        return None
    definitions = term.get("definitions")
    if not isinstance(definitions, dict):
        return None
    value = definitions.get(language)
    return value if isinstance(value, str) and value else None


def get_guidance(term_id, language, text_type=None, approved_only=True, path=None):
    """Return language-specific AI guidance, optionally limited to a text type."""
    if language not in ("uz", "en"):
        raise ValueError("language must be 'uz' or 'en'.")
    term = get_term(term_id, approved_only=approved_only, path=path)
    if term is None:
        return None
    guidance = term.get("ai_guidance")
    if not isinstance(guidance, dict):
        return None
    if text_type is not None:
        allowed_types = guidance.get("text_types", [])
        if text_type not in allowed_types:
            return None
    key = "explanation_{}".format(language)
    value = guidance.get(key)
    return value if isinstance(value, str) and value else None


def get_catalog_version(path=None):
    """Return the catalog version string, or None if it is absent."""
    catalog = load_catalog(path=path)
    version = catalog.get("catalog_version")
    return version if isinstance(version, str) else None
