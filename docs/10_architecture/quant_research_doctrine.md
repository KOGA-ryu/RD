- status: active
- canonical_for: quant_research_doctrine
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-05
- owner: shared

# Quant Research Doctrine

## Purpose

This file translates a set of external quantitative-research notes into `rudedude` terms.

It exists to answer four questions:

- how `rudedude` interprets the quant-research pipeline
- which parts of that doctrine already exist in the repo
- which parts are only partially represented today
- which ideas belong to explicit future variants rather than the current default path

This is a doctrine and mapping doc, not a silent rewrite of existing defaults.

## Core Doctrine

`rudedude` treats the research pipeline as:

`market data -> features -> labels -> dataset -> training -> prediction -> simulation -> decision/evaluation`

That ordering is deliberate.

- market data defines the point-in-time-safe base
- features and labels define reusable supervised-learning inputs and targets
- datasets make split and row membership explicit
- training produces models
- prediction produces scored rows
- simulation interprets those scored rows under explicit actionability, sizing, and replay rules

This means `prediction != profit`.

`rudedude` already separates:

- target definition from feature definition
- model fitting from scoring
- scoring from replay evaluation
- deterministic semantic artifacts from runtime execution records

That separation is the repo-native form of the quant doctrine that “prediction, execution, and PnL are not the same thing.”

This workflow is also iterative, not truly linear.

In repo terms, iteration means:

- changing targets or horizons is a spec change
- changing validation policy is a split-policy change
- changing prediction interpretation or actionability is a prediction/simulation-spec change
- failure should produce better next hypotheses, not ad hoc silent rewrites

## Doctrine In Repo Terms

### 1. Target engineering is first-class

The doctrine says not to predict raw price directly and to care deeply about the target definition.

In `rudedude`, that means:

- target semantics belong in `label_spec`
- target-window timing belongs in `label_set`
- the supervised target must remain explicit in `dataset_build`

Current repo state:

- the default label is `forward_return_5`
- this is already better than raw-price prediction
- it is still a simple-return baseline, not a log-return doctrine

Repo stance:

- current default is acceptable as a baseline
- log-return targets should arrive only as explicit future `label_spec` variants

### 2. Horizon choice is a semantic choice

The doctrine says horizon is a tradeoff, not a tuning footnote.

In `rudedude`, horizon affects:

- feature lookback policy
- label future-window policy
- dataset eligibility
- split viability
- simulation actionability

Current repo state:

- defaults are `5-back` feature context and `5-forward` label horizon
- readiness now blocks local ML prep when real cleaned history cannot realize that horizon honestly

Repo stance:

- keep the current default horizon as the stable baseline
- add future horizon variants explicitly rather than weakening the default just to make local data trainable

### 3. Simple baselines are legitimate

The doctrine says linear models are valuable because they expose signal presence and instability.

It also implies that model choice is only one part of the system. Loss function, deployment constraints, and evaluation discipline matter too.

Current repo state:

- the default `training_spec` is deterministic OLS regression
- this aligns with the doctrine

Repo stance:

- keep OLS as the baseline instrumentation path
- treat richer model families as future additions, not as the current center of gravity
- when the repo evolves, stronger loss and deployment-policy choices should become explicit training or prediction-spec payload, not hidden defaults

### 4. Prediction and execution must stay separate

The doctrine says prediction alone does not produce profit.

Current repo state:

- `prediction_spec` defines scored outputs from a model and dataset
- `simulation_spec` defines how scored rows become actions, fills, costs, and PnL
- same-bar action is disallowed in the current default simulation

Repo stance:

- this boundary is correct and should not collapse
- execution, capital, risk, and replay behavior belong in simulation or later execution-facing layers, not in the training stage

### 5. Drift and adaptation matter, but are not default behavior yet

The doctrine emphasizes:

- relationship drift
- feature-distribution drift
- normalized stability under transformed features
- rolling retraining tradeoffs
- regime awareness

Current repo state:

- the contracts are compatible with future drift-aware work
- the default specs do not yet make rolling retrain or drift inspection first-class
- the current active slice is still cleaned-data ML prep, not adaptive research policy

Repo stance:

- drift and adaptation are future explicit research-policy and spec work
- do not imply they are already implemented because the notes discuss them
- normalization-stability ideas belong most naturally in future feature-spec variants and drift reporting, not in silent train-time hacks

### 6. Overfitting control is a policy layer, not a slogan

The doctrine emphasizes validation discipline.

Current repo state:

- the local cleaned-data path currently uses `latest_holdout`
- readiness fails clearly when the data is insufficient to realize the current feature/label horizon
- this is a bounded plumbing gate, not a complete research-validation doctrine

Repo stance:

- the repo should eventually grow stronger validation families
- that must happen as explicit split-policy work once enough real cleaned history exists
- future work should make train/test/validation policy, statistical checks, and production monitoring more explicit rather than leaving them as informal practice

### 7. Execution, risk, and impact belong downstream

The doctrine emphasizes:

- decision rules
- capital allocation
- competition
- market impact
- fallback behavior under uncertainty

Current repo state:

- `simulation_spec` is the semantic home for these concerns
- the current default simulation remains intentionally simple

Repo stance:

- richer execution and risk semantics are future simulation-spec evolution
- they should not be smuggled into prediction or training defaults
- feedback-loop reasoning matters: once decisions affect the market, replay/evaluation assumptions must stay explicit

## Current Baseline Vs Future Doctrine

The current repo baseline remains:

- default `feature_spec`: lag-close, simple-return, and rolling-close baseline
- default `label_spec`: fixed-horizon simple forward return
- default `training_spec`: deterministic OLS baseline
- default `prediction_spec`: strict scored-output path over `dataset_build`
- default `simulation_spec`: simple deterministic next-bar evaluation path

This doctrine doc does **not** authorize:

- changing default typed IDs
- silently redefining current feature or label semantics
- silently replacing OLS as the baseline
- claiming rolling retraining or drift-aware policy is already implemented
- widening the active cleaned-data ML prep slice into model-optimization work

## Mapping To Current Contracts

### Feature contract

- current strength:
  - explicit point-in-time-safe feature rows
  - deterministic warmup and null policy
- current gap versus doctrine:
  - no EMA/log-return default family
  - no asynchronous or decay-weighted feature family yet

### Label contract

- current strength:
  - explicit forward-horizon target semantics
  - explicit incomplete-horizon exclusion
- current gap versus doctrine:
  - default target is simple forward return, not log return

### Training contract

- current strength:
  - explicit baseline model family
  - explicit feature/target selection
  - deterministic execution
- current gap versus doctrine:
  - no explicit loss-policy family beyond the fixed baseline
  - no rolling retrain policy family
  - no first-class drift-monitoring policy
  - no production-monitoring doctrine in the current training/prediction handoff

### Prediction contract

- current strength:
  - scoring remains separate from training
  - input and feature compatibility are explicit
- current gap versus doctrine:
  - no richer postprocessing or deployability policy families yet

### Simulation contract

- current strength:
  - explicit decision/action timing boundary
  - explicit replay semantics
- current gap versus doctrine:
  - default risk, cost, and execution assumptions are intentionally minimal
  - no impact-aware or competition-aware simulation policy yet

## Future Explicit Variants

The detailed doctrine justifies the following future families.

### `feature_spec_v2`

- EMA of returns
- log-return feature families
- stronger normalization-friendly temporal features
- explicit transformed-feature families motivated by normalized stability rather than raw-level persistence

### `label_spec_v2`

- fixed-horizon log-return targets
- alternative horizon families beyond the current simple forward-return baseline

### `training/research policy`

- rolling retraining policy
- rolling evaluation policy
- explicit loss-policy families once more than the OLS baseline exists
- drift inspection and reporting
- validation families beyond latest holdout
- production-monitoring hooks and reporting expectations
- stronger split families once enough real cleaned history exists

### `prediction/simulation evolution`

- richer decision rules
- stronger deployability rules
- slippage, fee, and risk-constraint variants beyond the current baseline

### `market-structure expansion`

- options-specific work should require explicit new contracts or spec families
- it should not drift into the current equity-style baseline implicitly

## Guidance For The Current Active Slice

The active slice remains:

- single-machine cleaned-data ML prep

That means the right near-term priority is still:

- truthful cleaned-parent assembly
- readiness inspection on real local data
- latest-holdout dataset prep only when readiness is green

The doctrine should guide future work, but it should not override the readiness gate or pull the repo into premature model-complexity work.

## Notes Carried Forward From The Full Detailed Version

The strongest additional ideas preserved from the fuller notes are:

- the pipeline is iterative, not merely staged
- target engineering should be understood as price -> price change -> log return progression
- loss choice and deployment constraints matter semantically once the repo grows past the baseline
- normalized stability is a useful framing for future feature and drift work
- overfitting control should eventually include stronger validation and monitoring policy, not only local holdout convenience
