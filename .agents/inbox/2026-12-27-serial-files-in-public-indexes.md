# Check published indexes when retiring a selectable mechanism

On 2026-12-27 UTC, after the simulator had switched to the five-bar leg,
the public site at `ab9ecaae` still listed `default.json` as a design.
`/exports/sim/index.md` also linked the old recordings. A direct consumer
following the default name still got a robot called Gyropup.

```sh
curl -fsS https://gyropup.com/designs/default.json | jq -r '.name, .leg.topology'
# Gyropup
# serial_knee_at_hip
git ls-files -- hardware/designs/default.json hardware/exports/sim/default hardware/exports/links | wc -l
# 72
```

The asset publisher copied whole directories and separately rewrote an old
manifest. The geometry estimator also chose the same file when no path was
given. Removing the training entry point left all three paths intact.

Exclude retired downloads from the site bundle, remove any second writer,
and test generated HTML, Markdown, discovery files and absence on disk.
Also test direct commands, old URLs and restored selections. A retired run
should never replay under the name of a current design. In #332 the explicit
historical input to `derive.mjs` still produced the same bytes after the
implicit default was removed. Check both `test:markdown` and the simulator
controls on Chromium and WebKit.

This does not invalidate old experiments. Shared inputs and illustration
pins still use the original hardware tree. Preserve those bytes and guide
readers from the software and site sources. See [the related pin
check](2026-12-27-hardware-docs-share-the-design-pin.md).

The [first loading check](https://github.com/Valpatel/gyropup/actions/runs/52181897115/job/161361188401)
reported `Source location contract changed` when the site rules also moved
the historical paths used to reproduce catalog thumbnails. Keep that mapping
stable. Apply the site policy in `site-files.mjs` before copying, indexing
or resolving links. The site builder itself is a declared input to the
guide posters, so record an actual capture on reviewed source even when
no change to the resulting pixels is expected.
