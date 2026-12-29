"""Tests for drawing looks and painting them as sprites.

Components
----------
- how: How is drawing a new person's look checked?
- how_parent: appearance.AppearanceEntity
"""
import itertools
import re

import numpy as np
import pytest
from emc2p.workflows import CreativeProcess

from story_simulator.appearance import (DATA, OUTFITS, PARTS, AppearanceEntity, components, compose, describe,
                                        draw_look, from_code, picture_prompt, to_code)


def every_shape():
    """Each combination of the parts that change the outline, in each outfit, colours cycling along."""
    base = draw_look(np.random.default_rng(0))
    colours = [[(p, c) for c in PARTS[p]["choices"]] for p in ("hairc", "skin", "eyes", "colour")]
    names = {p: list(PARTS[p]["choices"]) for p in PARTS}
    for i, (hair, body, extra, wear) in enumerate(itertools.product(names["hair"], names["body"], names["extra"], OUTFITS)):
        for worn in names[wear]:
            yield base | {"hair": hair, "body": body, "extra": extra, wear: worn} | dict(c[i % len(c)] for c in colours), wear


def test_draw_select_and_codes():
    p = AppearanceEntity()
    run = p(count=6, seed=3, keep={"hair": "curls"})
    assert run["options"] == AppearanceEntity()(count=6, seed=3, keep={"hair": "curls"})["options"]
    for o in run["options"]:
        assert to_code(from_code(o["code"])) == o["code"] and "hair=curls" in o["code"]
    kept = p(option_id="o2", entity_id="settler", wear="formal")["selection"]
    assert kept["components"] == components(from_code(run["options"][1]["code"]), "formal")


def test_a_picture_shows_the_look_in_one_outfit():
    look = draw_look(np.random.default_rng(1)) | {"extra": "none"}
    text = {part: PARTS[part]["choices"][look[part]]["text"] for part in PARTS}
    for wear, other in (("rags", "formal"), ("formal", "rags")):
        prompt = picture_prompt(look, wear)
        assert all(text[p] in prompt for p in PARTS if p not in (other, "extra"))
        assert text[other] not in prompt and text["extra"] not in prompt and prompt.startswith("Pixel art")
    with pytest.raises(ValueError):
        picture_prompt(look, "armour")


@pytest.mark.skipif(not hasattr(CreativeProcess, "picture"), reason="the pinned emc2p has no picture step yet")
def test_the_picture_step_asks_for_the_look_in_the_outfit(tmp_path):
    from emc2p.workflows.images import Picture

    class Maker:
        """An image maker that only notes what it was asked."""

        def make(self, prompt, references=()):
            return Picture(b"x", "image/png", "fake", "fake", prompt)

    p = AppearanceEntity(image_maker=Maker(), picture_dir=tmp_path)
    look = from_code(p(count=2, seed=1)["options"][1]["code"])
    assert p(picture_ids=["o2"], wear="formal")["pictures"][0]["prompt"] == picture_prompt(look, "formal")


@pytest.mark.parametrize("code", ["hair=curls", to_code(draw_look(np.random.default_rng(1))).replace("skin=", "skin=x")])
def test_bad_codes_are_refused(code):
    with pytest.raises(ValueError):
        from_code(code)


def test_every_shape_has_all_views():
    size = DATA["canvas"]
    for look, wear in every_shape():
        sprite = compose(look, wear)
        keys = {p.split("=")[0] for p in sprite["palette"].split()} | {"."}
        for view in ("pixels", "side", "left", "back"):
            rows = sprite[view].split("\n")
            assert [len(r) for r in rows] == [size["width"]] * size["height"]
            assert set(sprite[view]) - {"\n"} <= keys, (look, wear, view)
            assert "." not in rows[20].strip("."), (look, wear, view)  # nobody has a hole in the middle


def test_letters_mean_one_thing_and_nobody_has_a_mouth():
    owners = {}
    for part, spec in PARTS.items():
        for choice in spec["choices"].values():
            for key in choice.get("palette", {}):
                owners.setdefault(key, set()).add("outfit" if part in OUTFITS else part)
    assert all(len(o) == 1 for o in owners.values()), owners
    words = " ".join(describe(look) for look, _ in itertools.islice(every_shape(), 0, None, 7)) + str(DATA)
    assert not re.search(r"mouth|lips|smil|grin", words, re.I)
