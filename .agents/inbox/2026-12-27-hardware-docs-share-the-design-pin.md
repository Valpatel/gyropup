# A hardware README shares the published design’s tree identity

On 2026-12-27, [the illustration check](https://github.com/Valpatel/gyropup/actions/runs/52171573169/job/161327777961)
reported `Recorded hardware tree changed` after a four-line link addition in #330.
The ordinary site build, privacy and Markdown tests had passed.

```sh
git diff --name-only 50550e14 ba143b92 -- hardware
# hardware/actuators/wheel-hub-motor/README.md
git rev-parse ba143b92:hardware 50550e14:hardware
# 4a261575c4b693793811cefd91c3fd0a731045cb
# 346f5a5623560177390ad8cf207e5b8331ab5bae
```

[The public-tree check](../../tools/engineering/robot/readme_design.py) binds all
tracked files under `hardware/` in addition to individual CAD source hashes. Check
`git diff --stat HEAD -- hardware` for pending edits and compare `git rev-parse HEAD:hardware`
with `source.hardware_tree` in [the config](../../tools/engineering/robot/readme-design.json).

For guidance alone, use the [wheel research index](../../docs/research/air-tyre-hub-wheels.md)
or another path under `docs/` and keep the accepted tree intact. A genuine change
to the hardware tree needs the normal reviewed illustration refresh. Never update
a source pin just to clear the check. Matching this tree is only one prerequisite
for the scene, with no bearing on a wheel’s physical fit.
