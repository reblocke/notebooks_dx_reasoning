# Covariate adjustment teaching fixtures

These files reproduce the synthetic height and blood-pressure experiments supplied in the December 2026 covariate adjustment teaching packet. Each row is a constructed participant. All values are complete. Blank fields and missing-value codes are invalid. The height schema omits `z`. CSV values retain their supplied precision.

| Variable | Definition and domain |
|---|---|
| id | Unique one-based integer from 1–8 (height) or 1–16 (BP). |
| x | Pretreatment height in centimeters (158–186) or systolic BP in mmHg (constructed positive real value). |
| z | Dimensionless, centered, unit-sample-SD synthetic baseline feature in the BP cohort. |
| m1 | Single baseline forecast in outcome units. Equals baseline height or 145 + 0.6(x − 145) for BP. |
| m2 | Rich forecast in outcome units. Equals baseline height or m1 + √112 × z for BP. |
| mbad | Reverse-slope BP forecast in mmHg, 145 − 0.6(x − 145). Zero in the height file. |
| y0, y1 | Synthetic potential follow-up outcomes under control and treatment respectively, in cm or mmHg. Only the assigned outcome enters the observed trial. |

The production calculation derives forecasts from x and z. The three supplied score columns allow independent verification. The height effect is +2 cm for each participant; the 12-week BP effect is −5 mmHg. The scenarios use complete balanced assignment and complete outcomes. The JSON contains reference results, including the hypothetical 100-per-arm and binary examples. The binary proportions are unrelated to the BP cohort. The standard-library reference script constructs its data separately. Run it without arguments to verify its arithmetic. The SHA-256 manifest identifies the supplied packet files.
