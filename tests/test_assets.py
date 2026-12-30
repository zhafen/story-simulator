"""The image catalogue: complete, filterable by model, and enough for what Shore shows.

Components
----------
- how: How is the image catalogue checked?
- how_parent: scripts.assets
"""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import assets  # noqa: E402
from build_world_viewer import Plan, textured  # noqa: E402
from character_pictures import texture_tile  # noqa: E402

pytestmark = pytest.mark.slow  # loads a registry


@pytest.fixture(scope="module")
def rows():
    return assets.catalog()


def test_every_file_is_there_once_or_can_be_drawn(rows):
    """Every file is there once or can be drawn.

    Components
    ----------
    - how: How is an image noticed that is neither in the repository nor able to be drawn?
    - how_parent: scripts.assets.catalog
    """
    assert rows["file"].is_unique
    missing = rows[[not (ROOT / f).is_file() for f in rows["file"]]]
    assert (missing["prompt"] != "").all() and missing["model"].str.startswith("gemini-").all()


def test_filtering_by_model(rows):
    """Filtering by model.

    Components
    ----------
    - how: How is picking out one model's images checked?
    - how_parent: scripts.assets.catalog
    """
    gemini = assets.catalog("gemini")
    assert set(gemini["model"].str.split("-").str[0]) == {"gemini"}
    assert len(gemini) + len(assets.catalog("gpt-image")) == len(rows)


def test_shore_shows_only_catalogued_images(rows):
    """Shore shows only catalogued images.

    Components
    ----------
    - how: How is a world caught showing an uncatalogued image?
    - how_parent: scripts.assets.users
    """
    assert set(assets.users(ROOT / "data" / "shore")) <= set(rows["file"])


def test_a_texture_repeats_without_a_seam():
    """A texture repeats without a seam.

    Components
    ----------
    - how: How is the join between two repeats checked?
    - how_parent: scripts.character_pictures.texture_tile
    """
    tile = np.asarray(texture_tile("docs/images/textures/bare_ground.png")).astype(float)
    inside = np.abs(np.diff(tile, axis=1)).mean()
    assert np.abs(tile[:, 0] - tile[:, -1]).mean() < 2 * inside + 1
    assert np.abs(tile[0] - tile[-1]).mean() < 2 * inside + 1


def test_a_texture_covers_filled_shapes_only():
    """A texture covers filled shapes only.

    Components
    ----------
    - how: How is the choice of faces that a drawn material covers checked?
    - how_parent: scripts.build_world_viewer.textured
    """
    plan = Plan(0, 10, 16, 40)
    box = plan.box((0, 0, 4, 1), 0, 2, "#111111", "#222222")
    front, top = textured(plan, {"texture": {"file": "docs/images/textures/oak_boards.png", "width": 1.0}}, box)
    assert front["tx"] == top["tx"] and front["th"] == round(plan.tilt, 2) and top["th"] == round(16 * plan.k, 2)
    line = {"p": [0, 0, 1, 1], "f": None}
    assert textured(plan, {"texture": {"file": "docs/images/textures/oak_boards.png", "width": 1.0}}, [line]) == [line]
    assert textured(plan, {}, box) == box
    assert textured(plan, {"texture": {"file": "no/such.png", "width": 1.0}}, box) == box
