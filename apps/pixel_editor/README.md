# Pixel editor

A single static page (`index.html`) for touching up a sprite by hand on a
phone: tap a colour (Apollo palette, the gods' outline colour, or clear),
then tap or drag on pixels. Also fill, pick, mirror across the centre line,
undo/redo, and a 1×/3× preview. "Copy sprite text" gives the `palette:` line
and pixel rows a `sprite` component holds; "Load text below" reads them back.

It opens on the base character's front view, from
`scripts/sprite_drafts/base_template.py` (Instes's front body in Apollo
greys, trowel removed). Edits are kept in the browser's local storage.
