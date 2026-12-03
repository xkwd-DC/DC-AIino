# Provincial v12 model card

Retrospective annual grain-yield research, mainland China's 31 provincial units. Official bulletin yield in kg/ha replaces the legacy grain-output/all-crop-area ratio. Annual climate is observed for the target year: these models are not advance forecasts.

Primary rolling evaluation: train strictly before 2021, 2022 and 2023; historical features and training records restricted to 2018 onward. Test N=93. Fixed parameters and seed, no selection by test performance. The three saved models are outer-fold models, not full-data deployment models.

| Primary method | MAE (kg/ha) | RMSE (kg/ha) | pooled R² |
|---|---:|---:|---:|
| Previous year's yield | 100.824 | 145.816 | 0.978142 |
| XGBoost history + climate | 135.840 | 203.368 | 0.957483 |

The stronger naive baseline rules out a claim of demonstrated XGBoost advantage in this experiment. Climate-only XGBoost in 31-fold leave-province-out evaluation has pooled R²=-0.232361 (N=186). Remote sensing is exploratory because crop masking and QA have not been rebuilt nationally.

TreeSHAP explains the exact saved outer-fold model in kg/ha; additivity does not establish causal effects or forecast skill. Scenario inputs leave historical yields fixed and only alter climate values; these are model responses, not policy benefits.

Reproduction: see the bundled `docs/provincial-v12.md`, `protocol.json`, and `bundle_manifest.json`. Five internally inconsistent 2011 source records are flagged and excluded, not silently repaired. Historical published vintages are not a harmonized latest-revision series. No guarantee of zero software error, causal validity, or production readiness is made.
