# Pixel editor

A single static page (`index.html`) for touching up a sprite by hand on a
phone: tap a colour (Apollo palette, the gods' outline colour, or clear),
then tap or drag on pixels. Also fill, pick, mirror across the centre line,
undo/redo, and a 1×/3× preview. "Copy sprite text" gives the `palette:` line
and pixel rows a `sprite` component holds; "Load text below" reads them back.

It opens on the base character's front view, from
`scripts/sprite_drafts/base_template.py` (Instes's front body in Apollo
greys, trowel removed). Edits are kept in the browser's local storage.

The page is hosted as a Claude artifact, inside an iframe sandboxed without
`allow-modals`, so it must never call `alert`/`confirm`/`prompt`: the
browser ignores them there and `confirm()` returns false (which is why
"Reset to template" used to do nothing). Messages go to the inline `#msg`
line instead; Reset acts immediately and can be undone with ↶. Local
storage throws in that sandbox, so it's wrapped in try/catch and the page
simply starts from the template each visit there.
