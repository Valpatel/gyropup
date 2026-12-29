# Gyropup working rules

Use an isolated worktree from `dev`; preserve other sessions' source, builds and
processes. Track substantial work in an issue and PR. Read `.agents/SYMPTOM-INDEX.md`
before rediscovering a known incident, and record new durable findings in `.agents/`.
Changes require relevant checks and independent review before merge.

Documentation entrances follow the mini-hyperpage principle in [.github/CONTRIBUTING.md](.github/CONTRIBUTING.md):
What is it, why is it cool, and how to join. Badge collections are explicitly exempt from the prose budget.
Keep detailed content one click away, preserve old anchors, and bind realistic
CAD illustrations to their actual source revision; keep conceptual pixel art separate from engineering evidence.

## Which leg to use

Start at [the five-bar design](hardware/cad/README.md) before selecting CAD, a simulation,
a policy, a render or evidence. Each side has **two body-mounted RS-04s**, two passive
knees and a separately driven wheel at the closed apex. Check the actual joints, drives
and closure on both sides. A working policy or a file named `default` is insufficient.
Use [the current simulator](software/simulation/README.md) and its fresh output.
Read the [design selection note](software/simulation/design-selection.md) before using a
`default` path. `hardware/designs/default.json` preserves shared settings and historical
serial geometry. For a new leg use `build_leg.py`. The defaults in `build.py`,
`studies.py` and `cables.py` belong to the retired study.

The [serial leg](software/archive/serial-leg/README.md) is retired. Preserve historical
artifacts as evidence of their own revision. Use the [wheel section and intake check](docs/research/wheel-interface/README.md)
to distinguish the four-bolt carrier from the D69 single-shaft wheel. The two
hubs and the four purchased hip actuators have separate inventories.

## One shared website preview

Read [the preview lifecycle](.agents/domains/site-preview.md) before starting a
local website server. Use `npm run preview:status`, then `npm run dev` or
`npm run preview`. Normal previews share `http://127.0.0.1:8899`; do not invent a
new port, inline server, `http.server`, or detached per-worktree daemon to bypass
an occupied address. The launcher reuses the same served checkout and rejects a
different one. Coordinate with the current owner before stopping it or changing
the selected checkout; rebuilding its `dist/` updates the existing preview.

Tests may use `--ephemeral` (30-minute maximum, parent-bound) or import
`createSiteServer` and close it in `finally`/test teardown. Always record the
address and clean up the exact process you started. Keep at most one deliberate
user-facing preview after validation, and stop temporary captures/comparisons.
Never kill by process name or stop a shared terminal/agent scope.

## Public repository, public site

Never commit or publish absolute home paths, compute host names, LAN or tailnet addresses, or private repository
names. Generators write repository-relative paths; notes name a machine by its role ("a CAD host"). Run
`npm run build && npm run test:privacy`; see [the incident](.agents/inbox/2026-11-01-generated-exports-carried-home-paths.md).
