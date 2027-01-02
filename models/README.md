# Local models

Every model file the project runs or trains, kept on this machine only: git
ignores everything here but this README, and the Docker image leaves the folder
out. Deployment takes its models from the W&B registry, not from here.

`Settings.LOCAL_MODELS_DIRECTORY` points here; set `LOCAL_MODELS_DIRECTORY` in
`.env` to keep the weights on another disk. Plan:
`docs/plans/local-models.md`.

| Folder | Holds | Used by |
|---|---|---|
| `gguf/` | Chat model weights for llama.cpp | NB10 |
| `hf/` | Hugging Face cache (`HF_HOME`): Chronos-3, TimesFM 3.0, TabICLv2 | NB06 |
| `tabpfn/` | TabPFN weights (`TABPFN_MODEL_CACHE_DIR`) | NB06, NB10 |
| `trained/<notebook>/` | `model_{family}_{variable}_h{h}.joblib`, also logged to W&B | NB03–NB07 |

## Pinned files

A result cites the file it ran with by this SHA-256. A file whose hash differs
is a different model.

| File | Bytes | SHA-256 | Source |
|---|---|---|---|
| `gguf/gemma-4-E4B-it-Q4_K_M.gguf` | 4,977,171,584 | `85a896a047553e842f25297ee5b031d64ff30147d9c4af17b1e4b394cd1fab87` | Copied from `Trabajo-Integrador/models/` |
| `hf/…/chronos-3-synth-base/model.safetensors` | 946,782,092 | `aeb9b2386b99c019082f2ab969bfbdead270557f3179909435d617219a86b1aa` | Hugging Face `amazon/chronos-3-synth-base`, version `4fd8fc67` |
| `hf/…/chronos-3-base/model.safetensors` | 946,782,092 | `ff8ec0605f8fa6114fa8b9a379a016babb547c7dada91c007ac9bea7643a8ccc` | Hugging Face `amazon/chronos-3-base`, version `b65dbfd2` |
| `hf/…/timesfm-3.0-pytorch/model.safetensors` | 1,322,898,824 | `a7592b0a8432baee54483254e5647856911ce69e09d09a9bb65904b2d98f17da` | Hugging Face `google/timesfm-3.0-pytorch`, version `297aa8f8` |
| `hf/…/TabICL/tabicl-regressor-v2-20260212.ckpt` | 114,324,594 | `0db9cb538f114e79026bf08f45f41ad8dd7ad2de2aaca9a5ca8cd3bd9748ae7a` | Hugging Face `jingang/TabICL`, version `4dcd344e` |
| `tabpfn/tabpfn-v3.5-20260909.safetensors` | 876,027,932 | `ece4d67eadfea42eb0e610df5189bea60cb7f31073d81e9c7a019b76eacf0be3` | Hugging Face `Prior-Labs/tabpfn_3_5`, version `06bf2ba3` |
| `tabpfn/tabpfn-v3-regressor-v3_20260506_timeseries.ckpt` | 233,289,807 | `48ca82019fec74f08e15d56a157bbe728d6ec25c221f2ff2d4fd22fd4e09ec6e` | Hugging Face `Prior-Labs/tabpfn_3`, version `24a16a89` |
| `tabpfn/tabpfn-v2-regressor.ckpt` | 44,390,977 | `2ab5a07d5c41dfe6db9aa7ae106fc6de898326c2765be66505a07e2868c10736` | Hugging Face `Prior-Labs/TabPFN-v2-reg`, version `02a44705` |

TabPFN-3.5, TabPFN-TS-3 and TimesFM 3.0 have non-commercial licences: research
only, never in a product with real users.
