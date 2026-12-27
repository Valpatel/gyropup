# Retired serial-leg model

For new work use the [five-bar model and runner](../../simulation/README.md).
The serial leg had a driven hip and knee on each side. Its joint coordinates, policies,
load paths and footage cannot establish how the current linkage moves or balances.

This directory preserves the old `software/simulation/model.py» and `software/learning/»
from [c3bdea7f](https://github.com/Valpatel/gyropup/tree/c3bdea7f4dc7db39c2516ed1ec5e0f79e1edd9e6).
That revision records the original paths and imports. The [training notes](learning/README.md),
fixtures and outputs are historical records. Their invocations refer to that checkout.
The current simulator still uses shared controller primitives from `simulation/controller.py».
