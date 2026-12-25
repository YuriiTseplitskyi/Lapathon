"""Stand-in for Neo4j: answers the demo's Cypher queries from family.json."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

FAMILY_FILE = Path(__file__).with_name("family.json")

# The person filter of the queries. person_id is a list: one person can have several IDs.
_IDS = "WHERE any(id IN p.person_id WHERE id IN {ids}) "

PERSONS = (
    "MATCH (p:Person) "
    "RETURN p.person_id AS person_id, p.full_name AS full_name, p.birth_date AS birth_date"
)
BIRTHS = (
    "MATCH (p:Person)-[r:INVOLVED_IN]->(e:CivilEvent) "
    "RETURN e.event_id AS event_id, e.event_type AS event_type, r.role AS role, "
    "p.person_id AS person_id, p.full_name AS full_name"
)
INCOME = (
    "MATCH (p:Person)-[:HAS_INCOME]->(i:IncomeRecord)-[:FOR_PERIOD]->(per:Period) " + _IDS +
    "MATCH (org:Organization)-[:PAID_INCOME]->(i) "
    "RETURN p.person_id AS person_id, p.full_name AS full_name, per.year AS year, "
    "i.income_amount AS income_amount, org.name AS paid_by, org.org_type AS org_type"
)
PROPERTY = (
    "MATCH (p:Person)-[:HAS_RIGHT]->(r:OwnershipRight)-[:RIGHT_TO]->(prop:Property) " + _IDS +
    "RETURN p.person_id AS person_id, p.full_name AS full_name, prop.re_type AS re_type, "
    "prop.registration_date AS registration_date, r.share AS share"
)
VEHICLES = (
    "MATCH (p:Person)-[:OWNS_VEHICLE]->(v:Vehicle) " + _IDS +
    "RETURN p.person_id AS person_id, p.full_name AS full_name, "
    "v.make AS make, v.model AS model, v.year AS year"
)
ASSET_COUNT = (
    "MATCH (p:Person) " + _IDS +
    "RETURN p.person_id AS person_id, p.full_name AS full_name, "
    "COUNT { (p)-[:HAS_RIGHT|OWNS_VEHICLE]->() } AS asset_count"
)
PAYERS = (
    "MATCH (org:Organization)-[:PAID_INCOME]->(i:IncomeRecord)<-[:HAS_INCOME]-(p:Person) " + _IDS +
    "RETURN org.organization_id AS organization_id, org.name AS name, org.org_type AS org_type, "
    "collect(DISTINCT p.full_name) AS recipients, sum(toInteger(i.income_amount)) AS total_paid"
)


def load_family() -> dict[str, Any]:
    return json.loads(FAMILY_FILE.read_text(encoding="utf-8"))


class FamilyGraph:
    """
    The graph of family.json. Calling it runs one query, like the Neo4j driver would.

    It does not understand Cypher: it knows the queries above and refuses any other.
    """

    def __init__(self, family: dict[str, Any] | None = None):
        family = family or load_family()
        self._nodes = {n["key"]: n for n in family["nodes"]}
        self._rels = family["relationships"]
        self.queries: list[str] = []
        self._answers = [
            (self._pattern(PERSONS), self._persons),
            (self._pattern(BIRTHS), self._births),
            (self._pattern(INCOME), self._income),
            (self._pattern(PROPERTY), self._property),
            (self._pattern(VEHICLES), self._vehicles),
            (self._pattern(ASSET_COUNT), self._asset_count),
            (self._pattern(PAYERS), self._payers),
        ]

    def __call__(self, query: str) -> list[dict[str, Any]]:
        self.queries.append(query)
        for pattern, answer in self._answers:
            match = pattern.fullmatch(query)
            if match:
                ids = re.findall(r"'([^']*)'", match.group(1)) if pattern.groups else None
                return answer(ids)
        raise ValueError("the demo database only answers the demo's own queries")

    @staticmethod
    def _pattern(template: str) -> re.Pattern[str]:
        return re.compile(re.escape(template).replace(re.escape("{ids}"), r"(\[[^\]]*\])"))

    def _people(self, ids: list[str] | None) -> list[tuple[str, dict[str, Any]]]:
        return [
            (key, node["properties"]) for key, node in self._nodes.items()
            if node["label"] == "Person"
            and (ids is None or set(ids) & set(node["properties"]["person_id"]))
        ]

    def _out(self, key: str, *types: str) -> list[tuple[dict[str, Any], str]]:
        return [(r, r["to"]) for r in self._rels if r["from"] == key and r["type"] in types]

    def _props(self, key: str) -> dict[str, Any]:
        return self._nodes[key]["properties"]

    def _payer(self, income_key: str) -> dict[str, Any]:
        return next(
            self._props(r["from"]) for r in self._rels
            if r["type"] == "PAID_INCOME" and r["to"] == income_key
        )

    def _persons(self, ids):
        return [_pick(p, "person_id", "full_name", "birth_date") for _, p in self._people(ids)]

    def _births(self, ids):
        return [
            _pick(self._props(event), "event_id", "event_type")
            | {"role": rel["properties"]["role"]} | _pick(p, "person_id", "full_name")
            for key, p in self._people(ids) for rel, event in self._out(key, "INVOLVED_IN")
        ]

    def _income(self, ids):
        rows = []
        for key, person in self._people(ids):
            for _, income in self._out(key, "HAS_INCOME"):
                period = self._out(income, "FOR_PERIOD")[0][1]
                payer = self._payer(income)
                rows.append(
                    _pick(person, "person_id", "full_name")
                    | _pick(self._props(period), "year")
                    | _pick(self._props(income), "income_amount")
                    | {"paid_by": payer["name"], "org_type": payer["org_type"]}
                )
        return rows

    def _property(self, ids):
        return [
            _pick(person, "person_id", "full_name")
            | _pick(self._props(prop), "re_type", "registration_date")
            | _pick(self._props(right), "share")
            for key, person in self._people(ids)
            for _, right in self._out(key, "HAS_RIGHT")
            for _, prop in self._out(right, "RIGHT_TO")
        ]

    def _vehicles(self, ids):
        return [
            _pick(person, "person_id", "full_name") | _pick(self._props(car), "make", "model", "year")
            for key, person in self._people(ids) for _, car in self._out(key, "OWNS_VEHICLE")
        ]

    def _asset_count(self, ids):
        return [
            _pick(person, "person_id", "full_name")
            | {"asset_count": len(self._out(key, "HAS_RIGHT", "OWNS_VEHICLE"))}
            for key, person in self._people(ids)
        ]

    def _payers(self, ids):
        by_payer: dict[str, dict[str, Any]] = {}
        for key, person in self._people(ids):
            for _, income in self._out(key, "HAS_INCOME"):
                payer = self._payer(income)
                row = by_payer.setdefault(
                    payer["organization_id"],
                    _pick(payer, "organization_id", "name", "org_type")
                    | {"recipients": [], "total_paid": 0},
                )
                if person["full_name"] not in row["recipients"]:
                    row["recipients"].append(person["full_name"])
                row["total_paid"] += int(self._props(income)["income_amount"])
        return list(by_payer.values())


def _pick(properties: dict[str, Any], *names: str) -> dict[str, Any]:
    return {name: properties[name] for name in names}
