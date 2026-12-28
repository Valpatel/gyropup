# Use the five-bar leg

Start with the [mechanism](https://github.com/Valpatel/gyropup/blob/main/hardware/cad/README.md)
and [generate a fresh simulation](https://github.com/Valpatel/gyropup/blob/main/software/simulation/README.md).
Each side has two driven hips, two passive knees and one driven wheel.
Both lower links meet at the wheel axle.

The file named `default.json` records the retired serial leg. Its name is
historical. Keep the original bytes here because past studies pin them and
the five-bar simulation still reads shared settings such as the torque
limit and head payload. The new linkage comes from `fivebar.py`. Choose
`build_leg.py` for that mechanism. The old `build.py`, `studies.py` and
`cables.py` defaults belong to the serial study.

[Archived software](https://github.com/Valpatel/gyropup/tree/main/software/archive/serial-leg)
and old run data remain available for reproduction. Neither a historical
recording nor a successful simulator run establishes physical fit.
