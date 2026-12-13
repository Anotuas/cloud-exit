"""Build the plan: which devices to move, to what, and in which order.

Nothing here depends on Home Assistant, and nothing is written for a given home.
A route comes from one of these, so that any cloud device can get one:

1. the knowledge base, when people have listed a local way for this integration,
2. Home Assistant's own catalog, when the brand also has a local integration or
   uses a local standard,
3. what the device is for: a lock can always be replaced by a local lock.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

from .engine import (
    ASIDE,
    IntegrationInfo,
    Reach,
    Snapshot,
    Unit,
    Use,
    brand_key,
    cloud_domains,
    compute_score,
    declared_reach,
    unit_reach,
)
from .fit import Fit, fit, role_of

OTHER = "other"
APPLIANCE = "appliance"

# How much an effort weighs when steps are put in order.
WEIGHTS = {1: 1.0, 2: 2.0, 3: 3.5, 4: 6.0}

# Routes found in the catalog: the effort depends on how the device is reached.
CONNECTION_EFFORT = {"network": 2, "bluetooth": 2, "homekit": 2, "matter": 2}
RADIO_NAMES = {"matter": "Matter", "zigbee": "Zigbee", "zwave": "Z-Wave"}
STANDARD_ROUTES = {
    "matter": "matter",
    "zigbee": "zigbee_direct",
    "zwave": "zwave_direct",
}

LISTED, DEDUCED, REPLACED = range(3)
NEW_DEVICE = ("hardware",)


@dataclass(frozen=True, slots=True)
class Route:
    """A local way for a device, and what this home needs for it."""

    id: str
    tier: int
    effort: int
    at_hand: bool  # Already installed, or found on the local network.
    missing: tuple[str, ...]
    after: tuple[str, ...]
    data: Mapping[str, Any] = field(compare=False, hash=False)
    fit: Fit = field(default=Fit("unknown"), compare=False)

    @property
    def rank(self) -> tuple[Any, ...]:
        """Return the order of preference, the best first."""
        tier = REPLACED if self.effort == max(WEIGHTS) else self.tier
        sure = self.fit.state == "yes"
        return (not self.at_hand, tier, self.effort, len(self.missing), not sure)


@dataclass(slots=True)
class Step:
    """The devices of an integration that take the same route."""

    domain: str
    route: Route
    units: list[Unit] = field(default_factory=list)
    roles: list[str] = field(default_factory=list)
    options: dict[str, Route] = field(default_factory=dict)
    # What to buy for each route, with how many of them.
    shop: dict[str, dict[str, dict[str, Any]]] = field(default_factory=dict)
    # What is known about the models of these devices, for each route.
    fits: dict[str, Counter[Fit]] = field(default_factory=dict)
    ruled_out: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def id(self) -> str:
        """Return an id that stays the same from one day to the next."""
        return f"{self.domain}/{self.route.id}"

    def add(self, unit: Unit, role: str, routes: Iterable[Route]) -> None:
        """Add a device, and what each of its routes asks to buy."""
        self.units.append(unit)
        self.roles.append(role)
        for route in routes:
            if route.fit.state == "no":
                out = {"name": route.data["name"], "source": route.data["source"]}
                item = self.ruled_out.setdefault(route.id, {**out, "models": set()})
                item["models"].add(route.fit.model)
                continue
            self.fits.setdefault(route.id, Counter())[route.fit] += 1
            if route.id != self.route.id:
                self.options.setdefault(route.id, route)
            if shop := route.data["shop"]:
                items = self.shop.setdefault(route.id, {})
                item = items.setdefault(shop["search"]["en"], {**shop, "count": 0})
                item["count"] += 1

    def to_buy(self, route: Route) -> list[dict[str, Any]]:
        """Return what a route asks to buy for the devices of this step."""
        return list(self.shop.get(route.id, {}).values())

    def verdicts(self, route: Route) -> list[dict[str, Any]]:
        """Return what is known about the models of this step."""
        if route.data["type"] in NEW_DEVICE or route.tier == REPLACED:
            return []  # The device goes away: its model does not matter.
        return [
            asdict(verdict) | {"count": count}
            for verdict, count in self.fits[route.id].most_common()
            if verdict.model
        ]


class Planner:
    """Find the routes of a home."""

    def __init__(self, snapshot: Snapshot, knowledge: Mapping[str, Any]) -> None:
        """Keep what every route depends on."""
        self.snapshot = snapshot
        self.knowledge = knowledge
        self.roles = {role["id"]: role for role in knowledge["roles"]}

    def info(self, domain: str) -> IntegrationInfo:
        """Return an integration, even if it is not one, such as an app."""
        return self.snapshot.integrations.get(domain) or IntegrationInfo(domain, domain)

    def note(self, domain: str, roles: Iterable[str]) -> Any:
        """Return what there is to know about an integration, if it applies."""
        info = self.knowledge["integrations"].get(domain, {})
        about = info.get("note_roles")
        return info.get("note") if not about or set(about) & set(roles) else None

    def _brands(self, domain: str, unit: Unit) -> set[str]:
        """Return the brands of a device that are in the catalog."""
        catalog = self.snapshot.catalog
        found = {catalog.brand_of.get(domain), brand_key(unit.manufacturer or "")}
        return {key for key in found if key in catalog.brands}

    def _categories(self, domain: str, unit: Unit) -> set[str]:
        """Return what an integration is for.

        Community integrations rarely say it: look at the cloud integrations that
        Home Assistant has for the same brand.
        """
        if found := set(self.info(domain).categories):
            return found
        return {
            category
            for key in self._brands(domain, unit)
            for part in self.snapshot.catalog.brands[key].parts.values()
            if declared_reach(part) is Reach.CLOUD
            for category in part.get("categories", ())
        }

    def role(self, domain: str, unit: Unit) -> str:
        """Tell what a device is for, from its entities and its model."""
        models = self.knowledge["integrations"].get(domain, {}).get("models", {})
        return role_of(models, self._role(domain, unit), unit)

    def _role(self, domain: str, unit: Unit) -> str:
        """Tell what a device is for, from its entities."""
        # "climate.cool" is also a "climate".
        kinds = unit.kinds | {kind.partition(".")[0] for kind in unit.kinds}
        matching = [
            role
            for role in self.knowledge["roles"]
            if not kinds.isdisjoint(role["kinds"])
        ]
        categories = self._categories(domain, unit)
        if not categories.isdisjoint(self.knowledge["appliance_categories"]):
            # An oven has a switch, a door and a temperature. It is none of these.
            matching = [
                role
                for role in matching
                if not categories.isdisjoint(role["categories"])
            ]
            return matching[0]["id"] if matching else APPLIANCE
        return matching[0]["id"] if matching else OTHER

    def routes(self, domain: str, unit: Unit, role: str) -> list[Route]:
        """Return the local ways for a device, the best first.

        Those that do not suit its model come at the end, to say so.
        """
        info = self.knowledge["integrations"].get(domain, {})
        only = info.get("only", {})
        found: dict[str, Route] = {}

        def add(key: str, tier: int) -> None:
            item = self.knowledge["alternatives"][key]
            roles = only.get(key) or item.get("roles")
            if (
                key in found
                or role in item.get("not_for", ())
                or (roles and role not in (*roles, OTHER))
            ):
                return
            found[key] = self._listed(key, item, tier, domain, unit, role=role)

        for key in info.get("alternatives", ()):
            add(key, LISTED)
        # Those left out do not suit this device: the catalog must not add them back.
        domains = {
            self.knowledge["alternatives"][key].get("domain")
            for key in info.get("alternatives", ())
        }
        rule = self.knowledge["entry_rules"].get(domain)
        if rule and rule.get("mode", True) and domain not in domains:
            add("local_mode", LISTED)
        for route in self._deduced(domain, unit, role, domains):
            found.setdefault(route.id, route)
        brands = [
            self.snapshot.catalog.brands[key] for key in self._brands(domain, unit)
        ]
        if role not in (OTHER, APPLIANCE):
            if domain in self.snapshot.catalog.homekit or self._seen(
                "homekit_controller", unit, domain, shared=True
            ):
                add("homekit", DEDUCED)
            for standard in sorted({s for brand in brands for s in brand.standards}):
                if standard in STANDARD_ROUTES:
                    add(STANDARD_ROUTES[standard], DEDUCED)
            for key in self.roles[role]["replace"]:
                add(key, REPLACED)
        return sorted(
            found.values(), key=lambda route: (route.fit.state == "no", route.rank)
        )

    def _seen(
        self, domain: str | None, unit: Unit, source: str, *, shared: bool
    ) -> list[str]:
        """Return what Home Assistant already found on the network for a route."""
        names = self.snapshot.catalog.discovered.get(domain or "", [])
        if not shared:
            return names
        brands = {brand_key(unit.manufacturer or ""), brand_key(self.info(source).name)}
        return [n for n in names if any(b and b in n.casefold() for b in brands)]

    def _shop(
        self, item: Mapping[str, Any], role: str
    ) -> tuple[dict[str, Any] | None, list[str]]:
        """Return the words to search for, and the radio that they rely on."""
        about = self.roles.get(role, {})
        search, needs = item.get("search"), []
        if (radios := item.get("radios")) and (words := about.get("search")):
            has = self.snapshot.capabilities
            radio = next((r for r in radios if r in has), radios[0])
            search = {lang: f"{RADIO_NAMES[radio]} {w}" for lang, w in words.items()}
            needs = [radio]
        if not search:
            return None, []
        checks = [about.get("check") if needs else None, item.get("check")]
        return {"search": search, "checks": [c for c in checks if c]}, needs

    def _listed(
        self,
        key: str,
        item: Mapping[str, Any],
        tier: int,
        domain: str,
        unit: Unit,
        *,
        role: str,
    ) -> Route:
        """Build a route from the knowledge base."""
        shop, radio = self._shop(item, role)
        target = item.get("domain")
        same = target == domain or item["type"] == "setting"
        shared = item.get("shared", False)
        fits = item.get("fits", {})
        verdict = fit(fits, unit)
        # An update comes first, and the vendor may not offer it.
        effort = max(item["effort"], 2 if verdict.state == "firmware" else 1)
        # Matter being there says nothing about this device.
        installed = target in self.snapshot.integrations and not (same or shared)
        seen = self._seen(target, unit, domain, shared=shared)
        url = item["url"]
        action = None
        if item["type"] == "setting":
            action = {"type": "entry", "domain": domain}
            url = self.info(domain).documentation or url
        elif target and (item["type"] == "core" or installed):
            action = {"type": "setup", "domain": target}
        elif item["type"] == "hacs" and item.get("repo") and not same:
            action = {"type": "install", "repository": item["repo"]}
        return self._route(
            key,
            tier,
            effort,
            [*item["needs"], *radio],
            at_hand=bool(installed or seen),
            after=tuple(item.get("after", ())),
            verdict=verdict,
            data={
                "name": item["name"],
                "type": item["type"],
                "domain": target,
                "url": url,
                "setup": item["setup"],
                "limits": item["limits"],
                "about": fits.get("about"),
                "source": fits.get("source"),
                "warning": item.get("warning"),
                "shop": shop,
                "connection": None,
                "installed": installed,
                "found": seen,
                "same": same,
                "action": action,
            },
        )

    def _deduced(
        self, domain: str, unit: Unit, role: str, known: Collection[str | None]
    ) -> Iterable[Route]:
        """Find local integrations of the same brand, for the same purpose."""
        if role not in self.roles:
            return
        purposes = set(self.roles[role]["categories"])
        for key in sorted(self._brands(domain, unit)):
            for sibling, part in self.snapshot.catalog.brands[key].parts.items():
                if (
                    sibling in {domain, *known}
                    or sibling in self.knowledge["ignored"]
                    or not part.get("config_flow")
                    or part.get("integration_type") not in ("device", "hub")
                    or declared_reach(part) is not Reach.LOCAL
                    or purposes.isdisjoint(part.get("categories", ()))
                ):
                    continue
                connection = next(iter(part.get("connectivity", ())), "network")
                if connection in self.roles[role].get("not_by", ()):
                    continue
                needs = (
                    [connection] if connection in self.knowledge["equipment"] else []
                )
                installed = sibling in self.snapshot.integrations
                seen = self._seen(sibling, unit, domain, shared=False)
                yield self._route(
                    f"catalog_{sibling}",
                    DEDUCED,
                    CONNECTION_EFFORT.get(connection, 3),
                    needs,
                    at_hand=bool(installed or seen),
                    verdict=fit(None, unit),
                    data={
                        "name": part.get("name") or sibling,
                        "type": "core",
                        "domain": sibling,
                        "url": f"https://www.home-assistant.io/integrations/{sibling}/",
                        "setup": None,
                        "limits": None,
                        "about": None,
                        "source": None,
                        "warning": None,
                        "shop": None,
                        "connection": connection,
                        "installed": installed,
                        "found": seen,
                        "same": False,
                        "action": {"type": "setup", "domain": sibling},
                    },
                )

    def _route(
        self,
        key: str,
        tier: int,
        effort: int,
        needs: Iterable[str],
        *,
        at_hand: bool,
        verdict: Fit,
        data: dict[str, Any],
        after: tuple[str, ...] = (),
    ) -> Route:
        """Compare what a route needs with what this home already has."""
        needs = tuple(needs)
        missing = tuple(n for n in needs if n not in self.snapshot.capabilities)
        return Route(
            id=key,
            tier=tier,
            effort=1 if data["found"] else effort,
            at_hand=at_hand,
            missing=missing,
            after=after,
            fit=verdict,
            data=data | {"ready": [n for n in needs if n not in missing]},
        )


def _blockers(
    uses: Iterable[Use], units: Mapping[str, Unit], reaches: Mapping[str, Reach]
) -> set[str]:
    """Return what an automation waits for: devices, or a whole integration.

    A device that also works locally is no reason to wait: see `_twins`.
    """
    return {
        use.unit
        if use.unit and (use.unit in units or use.unit.startswith(ASIDE))
        else _whole(use.domain)
        for use in uses
        if reaches.get(use.unit or "") is not Reach.LOCAL
    }


def _whole(domain: str) -> str:
    """Name what is left once every device of an integration has moved."""
    return f"integration:{domain}"


def _moved(done: set[str], units: Mapping[str, Unit]) -> set[str]:
    """Return what no longer holds automations back."""
    left = {
        domain
        for unit in units.values()
        if unit.id not in done
        for domain in cloud_domains(unit)
    }
    domains = {domain for unit in units.values() for domain in cloud_domains(unit)}
    return done | {_whole(domain) for domain in domains - left}


def _in_order(
    steps: list[Step],
    waiting: Mapping[str, set[str]],
    equipment: Mapping[str, Any],
) -> list[Step]:
    """Put first what brings the most for the least effort.

    What has been bought for a step is there for the next ones, which is why the
    order is worked out one step at a time.
    """
    left, ordered = list(steps), []
    done: set[str] = set()
    owned: set[str] = set()

    def value(step: Step) -> tuple[float, str]:
        ids = {unit.id for unit in step.units}
        freed = sum(bool(w - done) and not w - done - ids for w in waiting.values())
        touched = sum(not w.isdisjoint(ids) for w in waiting.values())
        to_buy = [
            need
            for need in step.route.missing
            if need not in owned and equipment[need]["buy"]
        ]
        effort = WEIGHTS[step.route.effort] + len(to_buy)
        return (-(len(ids) + freed + touched / 4) / effort, step.id)

    while left:
        pending = {(step.domain, step.route.id) for step in left}
        ready = [
            step
            for step in left
            if not any((step.domain, key) in pending for key in step.route.after)
        ]
        step = min(ready or left, key=value)
        left.remove(step)
        ordered.append(step)
        done |= {unit.id for unit in step.units}
        owned |= set(step.route.missing)
    return ordered


def build_plan(
    snapshot: Snapshot, knowledge: Mapping[str, Any], keep: Collection[str] = ()
) -> dict[str, Any]:
    """Return the steps that lead to a home that works without the cloud.

    `keep` holds the ids of the steps that the user does not want to take.
    """
    planner = Planner(snapshot, knowledge)
    reaches = {unit.id: unit_reach(unit) for unit in snapshot.units}
    units = {u.id: u for u in snapshot.units if reaches[u.id] is Reach.CLOUD}
    local = sum(reach is Reach.LOCAL for reach in reaches.values())

    groups: dict[str, Step] = {}
    stuck = []
    for unit in units.values():
        found = []
        for domain in sorted(cloud_domains(unit)):
            role = planner.role(domain, unit)
            routes = planner.routes(domain, unit, role)
            found += [
                (route.rank, domain, role, routes)
                for route in routes[:1]
                if route.fit.state != "no"
            ]
        if not found:
            domain = min(cloud_domains(unit))
            stuck.append(_stuck(planner, domain, unit))
            continue
        _, domain, role, routes = min(found, key=lambda item: item[:2])
        step = Step(domain, routes[0])
        step = groups.setdefault(step.id, step)
        step.add(unit, role, routes)

    waiting = {
        automation.entity_id: blockers
        for automation in snapshot.automations
        if (blockers := _blockers(automation.uses, units, reaches))
    }
    chosen = [step for step in groups.values() if step.id not in keep]
    steps = _in_order(chosen, waiting, knowledge["equipment"])

    result = []
    moved: set[str] = set()

    def held() -> list[str]:
        free = _moved(moved, units)
        return [entity_id for entity_id, w in waiting.items() if w - free]

    for step in steps:
        moved |= {unit.id for unit in step.units}
        result.append(
            _describe(planner, step)
            | _entities(step, snapshot)
            | {
                "score": compute_score(local + len(moved), len(units) - len(moved)),
                "local": local + len(moved),
                "automations_left": len(held()),
            }
        )
    step_of = {
        unit.id: number for number, step in enumerate(steps, 1) for unit in step.units
    }
    return {
        "steps": result,
        "kept": [
            _describe(planner, step)
            for step in sorted(groups.values(), key=lambda s: s.id)
            if step.id in keep
        ],
        "stuck": sorted(stuck, key=lambda item: item["name"].casefold()),
        "step_of": step_of,
        "twins": _twins(snapshot, reaches),
        "equipment": _equipment(steps, knowledge["equipment"]),
        "score": result[-1]["score"] if result else compute_score(local, len(units)),
        "local": local + len(moved),
        "leftovers": _leftovers(planner, held()),
        "shop": _shop(snapshot, knowledge),
    }


def _shop(snapshot: Snapshot, knowledge: Mapping[str, Any]) -> dict[str, str]:
    """Return the shop of the country that is set in Home Assistant."""
    shop = knowledge["shop"]
    url = shop["countries"].get(snapshot.country or "", shop["default"])
    return {"name": shop["name"], "url": url}


def _leftovers(planner: Planner, held: Collection[str]) -> list[dict[str, Any]]:
    """Return the automations that still need the cloud once the plan is done."""
    return sorted(
        (
            {
                "name": automation.name,
                "integrations": sorted(
                    {planner.info(use.domain).name for use in automation.uses}
                ),
            }
            for automation in planner.snapshot.automations
            if automation.entity_id in held
        ),
        key=lambda item: item["name"].casefold(),
    )


def _stuck(planner: Planner, domain: str, unit: Unit) -> dict[str, Any]:
    """Describe a device without any local way."""
    role = planner.role(domain, unit)
    return {
        "name": unit.name,
        "domain": domain,
        "integration": planner.info(domain).name,
        "role": role,
        "note": planner.note(domain, [role]),
    }


def _describe(planner: Planner, step: Step) -> dict[str, Any]:
    """Return what the panel shows about a step."""
    counts = Counter(step.roles)
    options = sorted(step.options.values(), key=lambda route: route.rank)
    return {
        "id": step.id,
        "domain": step.domain,
        "integration": planner.info(step.domain).name,
        "note": planner.note(step.domain, step.roles),
        "roles": [{"id": role, "count": n} for role, n in counts.most_common()],
        "devices": sorted((unit.name for unit in step.units), key=str.casefold),
        "route": _public(step.route, step),
        "options": [_public(route, step) for route in options],
        "ruled_out": [
            item | {"models": sorted(item["models"])}
            for _, item in sorted(step.ruled_out.items())
        ],
    }


def _public(route: Route, step: Step) -> dict[str, Any]:
    """Return a route as sent to the panel."""
    return dict(route.data) | {
        "id": route.id,
        "effort": route.effort,
        "missing": list(route.missing),
        "shop": step.to_buy(route),
        "fits": step.verdicts(route),
    }


def _entities(step: Step, snapshot: Snapshot) -> dict[str, Any]:
    """Return what automations use, to carry over to the new devices."""
    ids = {unit.id for unit in step.units}
    entities: Counter[str] = Counter()
    touched = by_device = 0
    for automation in snapshot.automations:
        uses = [use for use in automation.uses if use.unit in ids]
        touched += bool(uses)
        by_device += any(use.entity_id is None for use in uses)
        entities.update({use.entity_id for use in uses if use.entity_id})
    return {
        "automations": touched,
        "automations_by_device": by_device,
        "entities": [
            {"entity_id": entity_id, "automations": count}
            for entity_id, count in sorted(
                entities.items(), key=lambda item: (-item[1], item[0])
            )
        ],
    }


def _twins(snapshot: Snapshot, reaches: Mapping[str, Reach]) -> list[dict[str, Any]]:
    """Return devices that already work locally, but not in automations.

    The device was added a second time through a local integration, and some
    automations still use the entities from the cloud.
    """
    names = {unit.id: unit.name for unit in snapshot.units}
    found: Counter[str] = Counter()
    for automation in snapshot.automations:
        found.update(
            {
                u.unit
                for u in automation.uses
                if reaches.get(u.unit or "") is Reach.LOCAL
            }
        )
    return [
        {"name": names[unit_id], "automations": count}
        for unit_id, count in found.most_common()
        if unit_id
    ]


def _equipment(
    steps: Iterable[Step], equipment: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Return what has to be added to the home, and the steps that need it."""
    needed: dict[str, list[int]] = {}
    for number, step in enumerate(steps, 1):
        for need in step.route.missing:
            needed.setdefault(need, []).append(number)
    return [
        {"id": need, "steps": numbers, **equipment[need]}
        for need, numbers in needed.items()
    ]
