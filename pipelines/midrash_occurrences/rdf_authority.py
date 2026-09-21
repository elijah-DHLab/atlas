"""Projection of Noam Kashi's JSON-LD into matchable composition records."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


def values(value: object | None) -> list[dict[str, object]]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]  # type: ignore[return-value]


def normalize_label(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        character for character in value if unicodedata.category(character) != "Mn"
    )
    value = value.replace("־", "-").replace("״", '"').replace("׳", "'")
    value = re.sub(r"[\s\-–—:;,./()\[\]{}\"']+", " ", value)
    return " ".join(value.split()).strip().casefold()


@dataclass(frozen=True)
class Work:
    uri: str
    code: str
    label_he: str | None
    label_en: str | None
    aliases_he: tuple[str, ...]
    nli_authority_ids: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "uri": self.uri,
            "code": self.code,
            "label_he": self.label_he,
            "label_en": self.label_en,
            "aliases_he": list(self.aliases_he),
            "nli_authority_ids": list(self.nli_authority_ids),
        }


class Authority:
    def __init__(self, works: list[Work]):
        self.works = sorted(works, key=lambda work: (work.code, work.uri))
        self.by_uri = {work.uri: work for work in works}
        aliases: dict[str, set[str]] = {}
        for work in works:
            for label in work.aliases_he:
                aliases.setdefault(normalize_label(label), set()).add(work.uri)
        self.aliases = aliases

    @classmethod
    def load(
        cls, path: Path, excluded_work_uris: set[str] | None = None
    ) -> "Authority":
        document = json.loads(path.read_text(encoding="utf-8"))
        nodes = {node["@id"]: node for node in document["@graph"]}
        excluded_work_uris = excluded_work_uris or set()
        available_work_uris = {
            str(node["@id"])
            for node in document["@graph"]
            if node.get("@type") == "mdr:Hibbur"
        }
        unknown_exclusions = excluded_work_uris - available_work_uris
        if unknown_exclusions:
            raise ValueError(
                "unknown RDF work exclusions: "
                + ", ".join(sorted(unknown_exclusions))
            )
        works: list[Work] = []
        for node in document["@graph"]:
            if node.get("@type") != "mdr:Hibbur":
                continue
            if node.get("@id") in excluded_work_uris:
                continue
            labels = values(node.get("rdfs:label"))
            hebrew = [
                str(label.get("@value"))
                for label in labels
                if label.get("@language") == "he" and label.get("@value")
            ]
            english = [
                str(label.get("@value"))
                for label in labels
                if label.get("@language") == "en" and label.get("@value")
            ]
            for entry_ref in values(node.get("mdr:hasCatalogEntry")):
                entry = nodes.get(entry_ref.get("@id"), {})
                for label in values(entry.get("rdfs:label")):
                    if label.get("@language") == "he" and label.get("@value"):
                        hebrew.append(str(label["@value"]))
            authority_ids: list[str] = []
            for mazal_ref in values(node.get("mdr:hasMazal")):
                mazal = nodes.get(mazal_ref.get("@id"), {})
                for identifier_ref in values(mazal.get("bf:identifiedBy")):
                    identifier = nodes.get(identifier_ref.get("@id"), {})
                    if (
                        identifier.get("bf:source", {}).get("@id") == "mdr:Auth_NLI"
                        and identifier.get("rdf:value")
                    ):
                        authority_ids.append(str(identifier["rdf:value"]))
            works.append(
                Work(
                    uri=str(node["@id"]),
                    code=str(node.get("dcterms:identifier", "")),
                    label_he=hebrew[0] if hebrew else None,
                    label_en=english[0] if english else None,
                    aliases_he=tuple(dict.fromkeys(hebrew)),
                    nli_authority_ids=tuple(dict.fromkeys(authority_ids)),
                )
            )
        return cls(works)

    def exact(self, label: str | None) -> list[Work]:
        if not label:
            return []
        return [
            self.by_uri[uri]
            for uri in sorted(self.aliases.get(normalize_label(label), set()))
        ]

    def contained(self, text: str | None) -> list[tuple[Work, str]]:
        """Return longest, non-redundant Hebrew aliases found in free text."""
        normalized_text = f" {normalize_label(text or '')} "
        candidates: list[tuple[int, str, str]] = []
        for alias, uris in self.aliases.items():
            if len(alias) < 4 or f" {alias} " not in normalized_text:
                continue
            for uri in uris:
                candidates.append((len(alias), alias, uri))
        candidates.sort(reverse=True)
        selected: list[tuple[Work, str]] = []
        selected_by_uri: set[str] = set()
        selected_aliases: list[str] = []
        for _, alias, uri in candidates:
            if uri in selected_by_uri:
                continue
            if any(alias in longer for longer in selected_aliases):
                continue
            selected.append((self.by_uri[uri], alias))
            selected_by_uri.add(uri)
            selected_aliases.append(alias)
        return selected
