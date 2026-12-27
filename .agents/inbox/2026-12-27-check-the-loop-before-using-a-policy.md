# Check the closed linkage before using a policy or replay

On 2026-12-27 at `c3bdea7f», `git show HEAD:software/learning/results/trained_model/robot.xml»
showed `hip_l», `knee_l» and `wheel_l». `git show HEAD:software/simulation/robot_v2.py»
showed `motor_f_l», `motor_r_l» and `wheel_l», passive knees and `connect name="apex_l"».
Both robots had three drives per side. The learning guide said it shared the CPU model
and `simulate.py» still selected that model without `--v2». A loadable policy and a
smooth recording therefore led to a plausible but obsolete leg.

Follow the [CAD entry](../../hardware/cad/README.md) and
[current simulation](../../software/simulation/README.md) first. Verify both sides in
the generated mechanism before recording or training. Never infer the topology from a
motor count, file name or completed rollout. Use the archive only for its own history.

This check identifies the linkage. It cannot settle the hub interface, validate the
masses, demonstrate stability or qualify any part for fabrication. See #324.
