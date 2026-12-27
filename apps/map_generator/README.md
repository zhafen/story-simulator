# Flat map generator

`index.html` is a self-contained page (published as the "Flat map generator"
artifact) for exploring a homebrewed way to lay out geography on a flat map:

1. The first region is a random point with a random geography (mountain,
   water, forest, plains, swamp). Its radius is a chi-squared draw times a scale.
2. Each next region starts from a random covered grid cell, moves a
   chi-squared distance at a uniform angle (redrawn if it leaves the map),
   and draws its geography. The chances are the shares of each geography
   nearby (a Gaussian kernel average over the grid, cut off at 3 widths)
   times the matrix, each row scaled to sum to 1.
3. Its radius is drawn the same way, times a size factor per geography.

Choices the description left open: later regions cover earlier ones (or only
fill empty ground, by a setting); if nothing lies within the kernel, the
starting point's geography is used alone. Each step has its own random
streams, so changing one setting doesn't reshuffle every other draw.

**Shape.** By default each step fills exactly one grid cell, all of one size
("Cell size"), until the map is full. The other shape is round regions with a
random radius, as described above. For cells the start, the chi-squared move and
the choice of geography are the same; a move that lands off the map or in a taken
cell is redrawn, and after 12 tries the empty cell nearest the last landing is
taken. Sizes by geography and overlaps don't apply. To form landmasses rather than
noise, cells start from a 2 km average move, a 1 km kernel and a matrix that favours
like near like 12 times more than for round regions.
