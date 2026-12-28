"""Personalities as a creative process: draw traits and quirks at random, rate each set, keep the best.

The same draw/rate/select steps names go through (`emc2p.workflows.NameEntity`),
fed from the reference tables `personality_traits.yaml` and `quirks.yaml`.

    personality = PersonalityEntity()
    personality(count=4)                                   # sets of traits, with guidelines
    personality(ratings=[{"option_id": "o1", "pros": [...], "cons": [...]}, ...])
    personality(option_id="o1", entity_id="settler_1")

Components
----------
- how: How does somebody new get traits and quirks of their own?
- how_parent: story_sim_new_people
"""
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import yaml
from emc2p.workflows import CreativeProcess
from emc2p.workflows.base import arg
from emc2p.workflows.creative import GenerateArgs, SelectArgs

TABLES = Path(__file__).parents[1] / "data" / "personality"


@dataclass(kw_only=True)
class PersonalityGenerateArgs(GenerateArgs):
    """How many sets to draw, and how many of each kind go in one.

    Components
    ----------
    - how: How is the makeup of a drawn personality specified?
    - how_parent: personality.PersonalityEntity.make_options
    """

    good: int = arg("Good traits per set.", 2)
    bad: int = arg("Bad traits per set.", 2)
    quirks: int = arg("Quirks per set.", 2)


@dataclass(kw_only=True)
class PersonalitySelectArgs(SelectArgs):
    """Which set is kept, and for whom.

    Components
    ----------
    - how: How is the kept personality given an owner?
    - how_parent: personality.PersonalityEntity.apply_selection
    """

    entity_id: str = arg("The entity receiving the personality.")


def read_table(path: Path) -> list[dict]:
    """A reference table's rows: wording, draw weight and positivity (0 if the table gives none).

    Components
    ----------
    - how: How are the rows to draw from loaded?
    """
    out = []
    for rows in yaml.safe_load(path.read_text()).values():
        numbers = {r["reference_value"]["quantity"]: r["reference_value"]["value"] for r in rows if "reference_value" in r}
        out.append({
            "text": next(r["description"]["value"] for r in rows if "description" in r),
            "weight": next((r["likelihood"]["value"] for r in rows if "likelihood" in r), 1.0),
            "positivity": numbers.get("Positivity", 0.0),
        })
    return out


class PersonalityEntity(CreativeProcess):
    """Give an entity a personality: random sets of traits and quirks, rated for fit, one kept.

    Components
    ----------
    - how: How are random traits turned into one fitting personality?
    """

    name: ClassVar[str] = "personality_entity"
    scoring: ClassVar[str] = "pros_cons"
    purpose: ClassVar[str] = "Give an entity a personality: draw sets of traits and quirks, rate each, keep the best."
    steps = (
        CreativeProcess.steps[0].with_args(PersonalityGenerateArgs),
        CreativeProcess.steps[1],
        CreativeProcess.steps[2].with_args(PersonalitySelectArgs),
    )

    def __init__(self, store=None, tables: Path = TABLES) -> None:
        super().__init__(store)
        traits = read_table(tables / "personality_traits.yaml")
        self.pools = {
            "good": [t for t in traits if t["positivity"] > 0],
            "bad": [t for t in traits if t["positivity"] < 0],
            "quirks": read_table(tables / "quirks.yaml"),
        }

    def make_options(self, rng, args) -> list[dict]:
        """Draw each set by the tables' weights, no entry twice within a set."""
        def draw(kind: str) -> list[str]:
            """`kind`'s share of one set."""
            pool = self.pools[kind]
            weights = [t["weight"] for t in pool]
            picked = rng.choice(len(pool), size=getattr(args, kind), replace=False, p=[w / sum(weights) for w in weights])
            return [pool[i]["text"] for i in picked]

        return [{kind: draw(kind) for kind in self.pools} for _ in range(args.count)]

    def rating_guidelines(self) -> list[str]:
        """What makes a set a good personality."""
        return [
            "pro: the traits pull against each other in an interesting way; con: two of them flatly contradict",
            "pro: it suggests what they would do in this place; con: it gives them nothing to do",
            "pro: you would recognise them after one meeting; con: could be anyone",
        ]

    def apply_selection(self, run: dict, option: dict, args) -> dict:
        """Say whose personality it is, and what it holds."""
        return {"entity_id": args.entity_id, "run_id": run["run_id"], **{k: option[k] for k in self.pools}}
