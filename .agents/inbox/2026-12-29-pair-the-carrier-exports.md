# Collect both sides of a carrier change on the same platform

A display mesh can change when the underlying part has no design edit.
For #325 on 2026-12-29, comparing a new x86_64 collection with the retained
aarch64 export gave 208 different STL files among 224 groups. The dependency
versions alone were a poor control. Recollecting the previous design beside
the new one isolated the [rotating carrier correction](2026-12-27-carrier-bores-own-the-fasteners.md).
These observations do not identify which runtime detail changed any historical triangle.

## Reproduce the pair

Use clean detached checkouts of the two commits below and the toolkit commit
`e662a1ce79b4f63f7352b9d065c5027f77d53a81`. Use the same isolated Python
environment for both, with CadQuery 2.8.0, cadquery-ocp 7.9.3.1.1, VTK
9.6.2, NumPy 2.5.4 and pytest. Node 22.15 or newer loads the repository's
vendored Three modules. Keep the toolkit and runtime read-only. Run these
commands from a checkout containing the comparison test with the candidate
hardware, producer files and retained illustration pins unchanged. Set
`TOOLKIT` to the absolute path of the clean toolkit checkout.

```sh
set -eu
umask 077
work=$(mktemp -d)
base=f8d7e18d153286cd514c4fdeeebc957cc7d31de3
new=55ef35ef2106f2a83f5d58d0e53a0709fd9b15b2
git worktree add --detach "$work/before" "$base"
git worktree add --detach "$work/after" "$new"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VTK_SMP_MAX_THREADS=2
worker=tools/site/assembly/collect_robot_parts.py
(cd "$work/before" && python -I -B "$worker" --toolkit "$TOOLKIT" --emit-brep --out "$work/control")
(cd "$work/after" && python -I -B "$worker" --toolkit "$TOOLKIT" --emit-brep --out "$work/candidate" --candidate-source "$new")
git worktree remove "$work/before"
git worktree remove "$work/after"
```

Save each worker's original `collection_sha256` separately at collection
time. Set `CONTROL_SHA` and `CANDIDATE_SHA` to those receipts. Expect a new
collection to have its own digest. For example, native library load order
can change. Compare every library name, hash and multiplicity.

```sh
export PYTHONPATH="$TOOLKIT/software:$PWD"
python -B tests/site/models/check_carrier_collection.py \
  --control "$work/control" --control-sha256 "$CONTROL_SHA" \
  --candidate "$work/candidate" --candidate-sha256 "$CANDIDATE_SHA" \
  --toolkit "$TOOLKIT" --out "$work/trace"
trace_motion() {
  python -B -c 'from cadagent.cli import main; raise SystemExit(main())' \
    motion-trace "$work/trace/reference.json" "$@"
}
trace_motion --poses-only --output "$work/trace/cli-poses.json"
cmp "$work/trace/commands.json" "$work/trace/cli-poses.json"
trace_motion "$work/trace/samples.json" --tolerance-mm 0.02 --output "$work/trace/cli-report.json"
cmp "$work/trace/samples-report.json" "$work/trace/cli-report.json"
rc=0
trace_motion "$work/trace/wrong.json" --tolerance-mm 0.02 --output "$work/trace/cli-wrong.json" || rc=$?
test "$rc" = 1
cmp "$work/trace/wrong-report.json" "$work/trace/cli-wrong.json"
```

The collection test loads actual candidate STL positions into a separate
test group on each existing renderer frame. The reference uses mechanical
hinges, ranges and pin closure. The test exercises the proposed frame assignment
without changing the historical site assembly. The retained mesh test remains
`python -B -m pytest -q tests/site/models/check_wheel_motion.py`. For pure
comparison controls, run `python -I -B tests/site/models/test_carrier_collection.py`.

## Evidence from this run

Both workers returned `COLLECTED_CANDIDATE_ONLY`, 224 groups, no final
errors and `adoption_approved=false`. Both runtime trees kept their starting
fingerprints. The two exports agreed on 479 native library entries, the
mount reference, assembly datums and all placement matrices. The only
changed design inputs were `fivebar.py` and `rig_integrity.py`. The collector
itself also changed to support exact candidate revisions.

- Exactly the left and right `screws_wheel` and `washers_wheel` STL files
  and bounds changed. Their four native files changed too.
- `turret.cartridge_body` had one extra BREP difference. The line after
  `Ve` at line 10555 changed from 4.69380273651436e-6 to
  4.68774426838745e-6 mm. Its coordinates and STL bytes matched. Keep both
  native digests. Mesh agreement cannot establish native equivalence.
- The control had a 13.116 mm miss at the modeled bores. The candidate
  axis comparison measured below 0.000001 mm on both sides.
- The trace covered all 51 required configurations, both closed loops and
  16 rigid groups. Maximum point, anchor and radius errors were 0.000026,
  0.000709 and 0.000025 mm respectively, rounded up, below the 0.02 mm limit.
  Fifteen live stances stayed within 0.000026 mm. The wrong parent agreed
  at home, missed by 6.48–6.63 mm at the low stance, and failed the trace
  for precisely the four fastener groups. Two captures gave identical traces.
  The CLI and library gave byte-identical command lists and reports.

| SHA-256 input or result | Digest on 2026-12-29 |
| --- | --- |
| Control collection | `3b6621bdd9de82a20da5ddc79650655d831acfd1629cb1699998855842c94258` |
| Candidate collection | `fa5b940a5d2339d98afe10e8dfc9d36b3afe81b0609d1f103ba3466a027be668` |
| CLI pose list | `e84ffd04eccb3dc1e1bb3d74aeae7cf0ecfe4d437b102c5aedc53ffd0b1022e7` |
| CLI candidate report | `567f3aa4b8dc63275fe216ae273677de90b700c068284fbbfe4881dbbbdf91bf` |
| CLI wrong-parent report | `d93daf2b1b3661b3cdddd77c750ea7e8765c030e51bd4ee85a6b97366c0d89a6` |

This is model evidence for one four-bolt reference. It cannot qualify a hub,
a D69 interface, a print or a complete assembly. Do not replace historical
meshes, source digests, drawing provenance or owner lists from this test.

### Check the retained hip print separately

Repeat a sampled surface comparison in the same checkout, after recording
both original collector digests. The utility verifies the two collections
and the unchanged sampler and print frame before and after the measurement.
It undoes the module transform for each side before using the original
print transform. Keep the JSON separate from any guide acceptance file.

```sh
python -IB tests/site/models/measure_carrier_hips.py \
  --control "$work/control" --control-sha256 "$CONTROL_SHA" \
  --candidate "$work/candidate" --candidate-sha256 "$CANDIDATE_SHA" \
  > "$work/hip-samples.json"
python -B -m pytest -q tests/site/models/test_carrier_hips.py
```

On 2026-12-29 two runs with the paired exports agreed on both sides.
Sampling every mesh vertex and face centre gave these maxima.

| Direction | Samples per side | Maximum in mm, rounded up |
| --- | ---: | ---: |
| Original to placed candidate | 44,470 | 0.156971 |
| Placed candidate to original | 19,828 | 0.136655 |

Both directions met the existing 0.3011 mm comparison limit. Each
deliberate 3 mm shift exceeded it. An unrelated sampler error must stop
the command. The diagnostic digest for the recorded inputs was
`27cf21950178154cd9545327ca49b0e7b03d2d0a444f390da091f12b8de64b58`.

These are sampled distances. The unexamined surface between sample points,
manufacturing clearances, load and physical fit remain open. The accepted
earlier collection and the print's own engineering record remain unchanged.
