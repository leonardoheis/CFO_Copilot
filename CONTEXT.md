# CFO Copilot

Forecasts quarterly financial results of listed companies and compares
forecasting models on the same evaluation harness.

## Language

### Tuning

**Setting**:
One exact combination of the values a model is trained with, such as 7 leaves,
50 trees and a shrinkage of 0.5.
_Avoid_: configuration, parameters, hyperparameters (as a single choice)

**Grid**:
All the settings a model may choose from, written by the author before a run.
_Avoid_: search space, parameter grid, config

**Chosen setting**:
The setting a model picked at one origin by the lowest error on its validation
rows.
_Avoid_: best parameters, tuned config
