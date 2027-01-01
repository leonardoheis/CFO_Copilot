# CHANGELOG

<!-- version list -->

## v0.16.0 (2026-12-31)

### Features

- **nb01c**: Compare the companies
  ([`221f100`](https://github.com/leonardoheis/CFO_Copilot/commit/221f10019cdb3d6ddd3f2fcb3d2414907e851c06))


## v0.15.0 (2026-12-30)

### Bug Fixes

- **docker**: Keep secrets, data and notebooks out of the image
  ([`ccbe4be`](https://github.com/leonardoheis/CFO_Copilot/commit/ccbe4bea6e0ea2f2048b67db08800ef0c8de9546))

### Features

- **nb05**: Add the LSTM forecaster
  ([`a64f022`](https://github.com/leonardoheis/CFO_Copilot/commit/a64f022b44780b26ba971104c68bfb793a8aa8f8))

- **nb05**: Add the LSTM's grid, Optuna ranges and frozen settings
  ([`770e0d4`](https://github.com/leonardoheis/CFO_Copilot/commit/770e0d4ae25268935aba3552247a0e20b12b320d))

- **nb05**: Add the runs and reports
  ([`62d16ae`](https://github.com/leonardoheis/CFO_Copilot/commit/62d16ae5c7f27e6c52fd0ca126930fea24bf5632))

- **nb05**: Add the two-sided test and the decision rules
  ([`a51b175`](https://github.com/leonardoheis/CFO_Copilot/commit/a51b17563bb2cd4626badd552901c561f6f0418a))

- **nb05**: Build each company's sequence
  ([`c86798b`](https://github.com/leonardoheis/CFO_Copilot/commit/c86798befc0b8290da96c18761efd7b68865e7c4))

- **nb05**: Check the LSTM's grid with Optuna
  ([`b8fdccd`](https://github.com/leonardoheis/CFO_Copilot/commit/b8fdccda96d26c2900c943a2c3734bc5c1981041))

- **nb05**: Choose the LSTM's setting on old data
  ([`82e49ff`](https://github.com/leonardoheis/CFO_Copilot/commit/82e49ffed30d665efc63eeebe106a7e75164f719))

- **nb05**: Freeze the LSTM's settings
  ([`52ae788`](https://github.com/leonardoheis/CFO_Copilot/commit/52ae788d269af129bba1b3318ea91bdd2d392706))

- **nb05**: Hold out groups of companies
  ([`9698bf7`](https://github.com/leonardoheis/CFO_Copilot/commit/9698bf791b6ede0ba63c223295685ada725036d9))

- **nb05**: Measure what each model costs to run
  ([`3d29d93`](https://github.com/leonardoheis/CFO_Copilot/commit/3d29d934bdab73395bffda48ea5d5187cb8074d5))

- **nb05**: Record the full run and its results
  ([`c960e19`](https://github.com/leonardoheis/CFO_Copilot/commit/c960e194ec0ab6e07363028494e39fdad2973218))

- **nb05**: Record the server costs and the W&B runs
  ([`3b8771e`](https://github.com/leonardoheis/CFO_Copilot/commit/3b8771ed03ef9733c83c3fcab4006f08551506b5))

- **nb05**: Save each fit so a run can stop any day
  ([`8cde2ee`](https://github.com/leonardoheis/CFO_Copilot/commit/8cde2ee30975745e92fb62efb7d72516f88308ef))


## v0.14.0 (2026-12-21)

### Bug Fixes

- **nb04**: Count pieces as they finish, and show unbounded intervals
  ([`12bdf45`](https://github.com/leonardoheis/CFO_Copilot/commit/12bdf45e6b899b1e8ff0705e72b99e3c845a540c))

### Features

- **docs**: Update plans and specs for NB04 results
  ([`379f85a`](https://github.com/leonardoheis/CFO_Copilot/commit/379f85a536c48f08f19f764b83c92d379f5db5fb))

- **evaluation**: Correct registered tests and compare with stored records
  ([`018aa36`](https://github.com/leonardoheis/CFO_Copilot/commit/018aa36976a53b888ec35fa8dc232c3cf041e032))

- **nb04**: Add the LightGBM, Ridge and ElasticNet learners
  ([`bebba2d`](https://github.com/leonardoheis/CFO_Copilot/commit/bebba2de4a52cd73f8ef76658fd10a7ca95afeec))

- **nb04**: Add the Optuna search that checks the grid
  ([`6fdeebd`](https://github.com/leonardoheis/CFO_Copilot/commit/6fdeebd430b1831f4c968f2b12c5562e7c4b28d1))

- **nb04**: Add the runs and reports
  ([`9121819`](https://github.com/leonardoheis/CFO_Copilot/commit/91218198de632774e1732a52e7b4af3969ef15cd))

- **nb04**: Build the rows of one task
  ([`61c3488`](https://github.com/leonardoheis/CFO_Copilot/commit/61c34888cd55bc7e6002318362d580319559bf59))

- **nb04**: Draw the charts in the notebook and add them to W&B
  ([`636a72e`](https://github.com/leonardoheis/CFO_Copilot/commit/636a72ee9715d5fc76b0ec1a9c864fc1d2368af9))

- **nb04**: Explain LightGBM by sector, and keep it out of the API
  ([`e01d49d`](https://github.com/leonardoheis/CFO_Copilot/commit/e01d49dde5acb2bab1faa4228830e43b747c30f8))

- **nb04**: Name the feature groups
  ([`f1e608a`](https://github.com/leonardoheis/CFO_Copilot/commit/f1e608ade365b0eddba28f7287957e29e60c7292))

- **nb04**: Record the full run and its results
  ([`2177876`](https://github.com/leonardoheis/CFO_Copilot/commit/21778761181e5dbcd8938e16a8235aa2a487170b))

- **nb04**: Register the models and their variants
  ([`bf9173f`](https://github.com/leonardoheis/CFO_Copilot/commit/bf9173f8e87e44d27456029b67a4c73bdb5eeb85))

- **nb04**: Tune and fit inside the training rows
  ([`d060919`](https://github.com/leonardoheis/CFO_Copilot/commit/d0609196c9069748fbcd445a0c2e3fa3f5dba089))

- **playground**: Add the repeatable SEC restatement check
  ([`845eb5e`](https://github.com/leonardoheis/CFO_Copilot/commit/845eb5ef17e9bf4909a0bd3a4c597a343e949629))

- **playground**: Generate the cumulative model comparison charts
  ([`8bc6296`](https://github.com/leonardoheis/CFO_Copilot/commit/8bc62962a3d1a9c4aeb270c2ec705fc781c476b2))


## v0.13.0 (2026-12-15)

### Features

- **data**: Add the corrected N8 pair's results
  ([`2c3f979`](https://github.com/leonardoheis/CFO_Copilot/commit/2c3f9791a6ee9549e3198a0cacc7dfd9c619aa97))

- **provenance**: Require committed source before NB03's corrected run
  ([`ec02062`](https://github.com/leonardoheis/CFO_Copilot/commit/ec02062680be7de5eb253801362b457b14c872f3))


## v0.12.1 (2026-12-12)

### Bug Fixes

- **nb03**: Align the N8 pair's windows and harden the harness seams
  ([`13aeb26`](https://github.com/leonardoheis/CFO_Copilot/commit/13aeb269c47a020afdd00fb108c584b1bcfe5e31))


## v0.12.0 (2026-12-09)

### Bug Fixes

- **diagnostics**: Stop ydata-profiling sending telemetry
  ([`29f9565`](https://github.com/leonardoheis/CFO_Copilot/commit/29f956595a132e8749c1fec79c12edb2545e6215))

- **specs**: Update issue report and PR status
  ([`cec6dab`](https://github.com/leonardoheis/CFO_Copilot/commit/cec6dab40211c3c0ce7838b2aed4366417b70b1e))

### Features

- **data**: Add new model results in parquet format
  ([`c300adb`](https://github.com/leonardoheis/CFO_Copilot/commit/c300adb6254c8e0a35d787b77ee4ba062df4e3ea))

- **docs**: Add handoff for NB03 results and comparison
  ([`ff6488b`](https://github.com/leonardoheis/CFO_Copilot/commit/ff6488b00cb568d4ff87178a61b1c02320887af8))

- **docs**: Update thesis log for NB03 statistical models
  ([`1c58513`](https://github.com/leonardoheis/CFO_Copilot/commit/1c58513fea575f0ccf3163db7453c44537b2808a))

- **evaluation**: Add error comparison and reporting features
  ([`f6280f8`](https://github.com/leonardoheis/CFO_Copilot/commit/f6280f813ae67f561737f58faf3f7fbcff57ec05))

- **evaluation**: Bump harness to nb02-v1.2.0
  ([`3b080d5`](https://github.com/leonardoheis/CFO_Copilot/commit/3b080d57c665b5b8612013e442927b54eec53047))

- **model-store**: Implement ModelStore for trained models
  ([`07aaf1e`](https://github.com/leonardoheis/CFO_Copilot/commit/07aaf1ed71c9c0650314a2c7b465e0bdd47157e7))

- **quality-gates**: Add near threshold for early warnings
  ([`ddc8a7c`](https://github.com/leonardoheis/CFO_Copilot/commit/ddc8a7c392299b5ce5a08d5f1aae3e399f2da229))

- **quality-gates**: Call fully covered near rows "at its floor"
  ([`e5b0e1e`](https://github.com/leonardoheis/CFO_Copilot/commit/e5b0e1e0d5619fe4a33cb5f6dd535ae2975994a4))

- **skills**: Add the handoff skill with one archived file per handoff
  ([`026773f`](https://github.com/leonardoheis/CFO_Copilot/commit/026773f156df05d03ae3be7fda6f46777273ad90))

- **statistical**: Add regression_window to imports
  ([`e725954`](https://github.com/leonardoheis/CFO_Copilot/commit/e725954890b3342751a4e70942c24add1cf7bc98))

- **statistical**: Add tests for AutoARIMA functionality
  ([`a4a750f`](https://github.com/leonardoheis/CFO_Copilot/commit/a4a750f3f26d9a019c31a7c87469d9afefeda98c))

- **statistical**: Build ETS, Theta and AutoARIMA per target family
  ([`1b15b9b`](https://github.com/leonardoheis/CFO_Copilot/commit/1b15b9bf0ae1734df02cdecbbb4dd438d97b0509))

- **statistical**: Forecast SARIMAX per horizon and refit its orders by maximum likelihood
  ([`c1e8247`](https://github.com/leonardoheis/CFO_Copilot/commit/c1e82474ee49e8e70411c9f1447408b3dacfe9e8))

- **statistical**: Implement fitting series functionality
  ([`5b17f63`](https://github.com/leonardoheis/CFO_Copilot/commit/5b17f635c9738b04749a51144f19e110a30c610f))

- **statistical**: Implement StatisticalForecaster class
  ([`420045c`](https://github.com/leonardoheis/CFO_Copilot/commit/420045c8ccc12cd9325cfd41507936f66286a88c))

- **statistical**: Lag SARIMAX regressors by the horizon
  ([`fc5cfa8`](https://github.com/leonardoheis/CFO_Copilot/commit/fc5cfa8cdd3609c5c54772fae4517af2d50ee6ed))

- **statistical**: Update AutoARIMA handling for history
  ([`b04dd12`](https://github.com/leonardoheis/CFO_Copilot/commit/b04dd12b8ea7c3f76bc38ffe205a9cbecf7a0afb))

- **statistical**: Update statistical model specifications
  ([`89bddbf`](https://github.com/leonardoheis/CFO_Copilot/commit/89bddbffe9e76efdfbe8514bfbe88b00a22b5252))

- **statistical-models**: Implement frozen-order models
  ([`9df10c6`](https://github.com/leonardoheis/CFO_Copilot/commit/9df10c69829f527827d020f99a93bab723dab5ab))

- **viability**: Add minimum viable history function
  ([`f653550`](https://github.com/leonardoheis/CFO_Copilot/commit/f6535502867984b4173583bf3cda57d48319c3f3))


## v0.11.0 (2026-12-02)

### Features

- **tests**: Add tests for snapshot copying behavior
  ([`6a0bb0a`](https://github.com/leonardoheis/CFO_Copilot/commit/6a0bb0a4aef8ad44d157a6f34e73d1d93ab3461c))


## v0.10.0 (2026-12-02)

### Features

- **quality**: Add per-file mutation testing with a baseline snapshot
  ([`69dfde0`](https://github.com/leonardoheis/CFO_Copilot/commit/69dfde0bf7fbf3118198b9ac226cb720cad49047))


## v0.9.0 (2026-11-19)

### Features

- **evaluation**: Enhance baseline forecaster for folds
  ([`ba448a3`](https://github.com/leonardoheis/CFO_Copilot/commit/ba448a30d81eb6a4c18c0118360a9ee90d9c4e5d))

- **provenance**: Enhance data freeze identification
  ([`3e1a868`](https://github.com/leonardoheis/CFO_Copilot/commit/3e1a868e7a5d7b04fa59fa460cc07b08967baa64))

- **results**: Implement run ID management for evaluations
  ([`b627b3d`](https://github.com/leonardoheis/CFO_Copilot/commit/b627b3dd72f6cf81063d261ec0685c39df097a4b))

- **skills**: Add new skills for Python development
  ([`c195e74`](https://github.com/leonardoheis/CFO_Copilot/commit/c195e74e7056f987ac0a388ab0ac3431fe4e1f70))


## v0.8.0 (2026-11-18)

### Features

- **models**: Add local models directory and configuration
  ([`f938290`](https://github.com/leonardoheis/CFO_Copilot/commit/f938290d38a290df5c8aaa1b25df700ccee7dd18))


## v0.7.0 (2026-11-18)

### Features

- **evaluation**: Add error scaling functions and tests
  ([`987be79`](https://github.com/leonardoheis/CFO_Copilot/commit/987be799f41ef6ad952b4523593015c255749548))

- **evaluation**: Add evaluation models and settings
  ([`96d168d`](https://github.com/leonardoheis/CFO_Copilot/commit/96d168daf246d50b02dd2679288f939fc5b32552))

- **evaluation**: Add interval metrics and scoring
  ([`e6303b9`](https://github.com/leonardoheis/CFO_Copilot/commit/e6303b9a8c759d60ace0cdf9fe63d59406dbdfa2))

- **evaluation**: Add jackknife interval methods and tests
  ([`1f2320f`](https://github.com/leonardoheis/CFO_Copilot/commit/1f2320fee9df1ada590079f799b735daf090adaf))

- **evaluation**: Add per-company conformal intervals to the harness
  ([`f744e00`](https://github.com/leonardoheis/CFO_Copilot/commit/f744e006864a0c75e474a5ce68da5bd2a1199315))

- **evaluation**: Add point metrics and metrics calculations
  ([`5d6f041`](https://github.com/leonardoheis/CFO_Copilot/commit/5d6f0411f32606250d58cffd73e300ebed97e37d))

- **evaluation**: Add results store and provenance tracking
  ([`b6f1ae1`](https://github.com/leonardoheis/CFO_Copilot/commit/b6f1ae1e3ffb989b9eee1bfa016e1325e0f2d5fc))

- **evaluation**: Enhance drift calculations with history
  ([`4d72557`](https://github.com/leonardoheis/CFO_Copilot/commit/4d7255789eafb44208cee96127bb04427751b822))

- **evaluation**: Enhance evaluation harness and metrics
  ([`0ed333e`](https://github.com/leonardoheis/CFO_Copilot/commit/0ed333ed4e03627cc000410230733e95e0d59c98))

- **evaluation**: Enhance evaluation harness with provenance tracking
  ([`741affa`](https://github.com/leonardoheis/CFO_Copilot/commit/741affaff4f11741b0f692d86c8d40ac59b11278))

- **evaluation**: Freeze the NB02 harness as nb02-v1.0.0
  ([`8bed651`](https://github.com/leonardoheis/CFO_Copilot/commit/8bed651d1b4546489345bd92db236920994063ab))

- **evaluation**: Implement baseline forecasting and tests
  ([`fd959b3`](https://github.com/leonardoheis/CFO_Copilot/commit/fd959b33fab8ed35fcb8a09248be948d5fdf7c61))

- **evaluation**: Implement Diebold-Mariano test
  ([`9da1f7d`](https://github.com/leonardoheis/CFO_Copilot/commit/9da1f7dc68035047e023cf3dd985bca7c2ce0b02))

- **evaluation**: Implement EvaluationHarness and tests
  ([`f0e91b1`](https://github.com/leonardoheis/CFO_Copilot/commit/f0e91b10f9510aae1fb91ebf2ca93073f802414f))

- **evaluation**: Implement full evaluation harness run
  ([`22774b1`](https://github.com/leonardoheis/CFO_Copilot/commit/22774b1769feacb96b520aaafaff995466f49798))

- **evaluation**: Implement leakage assertions and tests
  ([`2b4edf9`](https://github.com/leonardoheis/CFO_Copilot/commit/2b4edf9810e37f56972c881e69e99827c2173b34))

- **evaluation**: Implement leave-one-company-out splits
  ([`d3b032b`](https://github.com/leonardoheis/CFO_Copilot/commit/d3b032b03770a4da83ce2453544e00350cc19050))

- **evaluation**: Implement protocol A splits and exceptions
  ([`1050a00`](https://github.com/leonardoheis/CFO_Copilot/commit/1050a001f9fc42dc7ced65236625b2b401d1cbc0))

- **evaluation**: Implement Protocol B for new companies
  ([`9275fb9`](https://github.com/leonardoheis/CFO_Copilot/commit/9275fb92da51eec92232df6e63f0f8d78c6684ec))

- **evaluation**: Pass Checkpoint 3 in NB02 with sector findings
  ([`ddfe8d2`](https://github.com/leonardoheis/CFO_Copilot/commit/ddfe8d2135f0f919bf0deb804b6622da28adf11a))

- **evaluation**: Update evaluation settings and tests
  ([`4613f6c`](https://github.com/leonardoheis/CFO_Copilot/commit/4613f6c19bd72a51203a92359d43ff80f2ba11e7))

- **evaluation**: Update thesis and evaluation harness logs
  ([`a4e16c9`](https://github.com/leonardoheis/CFO_Copilot/commit/a4e16c98413c8c4316ac4c69722a7e559fc258c1))

- **playground**: Add evaluation harness notebook
  ([`07bfe8b`](https://github.com/leonardoheis/CFO_Copilot/commit/07bfe8b38ab57bfbf74567481fda6ff3835207bc))

- **results**: Add new parquet files for model outputs
  ([`490ddda`](https://github.com/leonardoheis/CFO_Copilot/commit/490ddda8cec11fe1447426a1a6899d68331d1639))


## v0.6.1 (2026-11-02)

### Bug Fixes

- **ci**: Deploy to Render only after Lint and Test succeeds
  ([`56e514d`](https://github.com/leonardoheis/CFO_Copilot/commit/56e514d19abdb01f3aa396e5c36925c9673ea2d8))


## v0.6.0 (2026-11-02)

### Features

- **dependencies**: Add seaborn to project dependencies
  ([`961ccea`](https://github.com/leonardoheis/CFO_Copilot/commit/961ccea56703ec81d10ad79625c8368599ccc932))


## v0.5.0 (2026-11-02)

### Bug Fixes

- **data**: Drop mis-scaled SEC share counts
  ([`5462bd5`](https://github.com/leonardoheis/CFO_Copilot/commit/5462bd5d69b9697705361eaa221136fcace0f0e7))

- **playground**: Update log figure names for clarity
  ([`3eb4496`](https://github.com/leonardoheis/CFO_Copilot/commit/3eb449638bead19e16e77ab36ad2f1e6bc4ffd9f))

- **schema**: Rename FRED macro columns for accuracy
  ([`7332722`](https://github.com/leonardoheis/CFO_Copilot/commit/73327224c498f121a6bc3dfe305f6a76e0a4c02c))

### Features

- **data**: Add flags for COVID, structural breaks, and outliers
  ([`86b0dd5`](https://github.com/leonardoheis/CFO_Copilot/commit/86b0dd5b9f52f8c95ab3992d2aeb566dc65a4470))

- **data**: Establish panel store for financial data management
  ([`86b0dd5`](https://github.com/leonardoheis/CFO_Copilot/commit/86b0dd5b9f52f8c95ab3992d2aeb566dc65a4470))

- **data**: Implement load_consolidated function
  ([`4b1692a`](https://github.com/leonardoheis/CFO_Copilot/commit/4b1692a64ce1d1bd0b0182a1db1771e80c8917b3))

- **data**: Implement missing value ledger for financial data
  ([`86b0dd5`](https://github.com/leonardoheis/CFO_Copilot/commit/86b0dd5b9f52f8c95ab3992d2aeb566dc65a4470))

- **data**: Load and validate structural breaks from YAML
  ([`86b0dd5`](https://github.com/leonardoheis/CFO_Copilot/commit/86b0dd5b9f52f8c95ab3992d2aeb566dc65a4470))

- **data**: Re-ingest mis-scaled panels and rebuild panel_long
  ([`185eabf`](https://github.com/leonardoheis/CFO_Copilot/commit/185eabf584e6a0da7559e081d91c39f20552dc44))

- **data**: Update processed data files and reingest ledger
  ([`6b3be3b`](https://github.com/leonardoheis/CFO_Copilot/commit/6b3be3b5d4873d32445805e887ac16d4ebcfc8f9))

- **diagnostics**: Add transform comparison functionality
  ([`2ba8fee`](https://github.com/leonardoheis/CFO_Copilot/commit/2ba8feef9d67ba1d9439c12d68886438a0ed0dc1))

- **docs**: Add code smells remediation implementation plan
  ([`32721ca`](https://github.com/leonardoheis/CFO_Copilot/commit/32721ca799b22fc828b80f841fb2a15bc45c9e2a))

- **docs**: Add plans and specs for shares outstanding fixes
  ([`b122ba1`](https://github.com/leonardoheis/CFO_Copilot/commit/b122ba139e64ca903bb8ea79ac7625efd87c78b7))

- **docs**: Add specifications for EDA and feature engineering
  ([`dd88207`](https://github.com/leonardoheis/CFO_Copilot/commit/dd88207664563c80560185018765def4b0b9b694))

- **docs**: Create specification for NB00 ingestion and consolidation
  ([`dd88207`](https://github.com/leonardoheis/CFO_Copilot/commit/dd88207664563c80560185018765def4b0b9b694))

- **domain**: Add forecast target variables and refactor imports
  ([`6c9c2ad`](https://github.com/leonardoheis/CFO_Copilot/commit/6c9c2adfc5569f446733120d5bde71dd480716b8))

- **eda**: Actionable EDA framework with feature audit and decision table
  ([`fcf1d92`](https://github.com/leonardoheis/CFO_Copilot/commit/fcf1d926123a63355a2a9b0309a6490a9fddaf25))

- **evaluation-harness**: Implement evaluation harness structure
  ([`cac7dce`](https://github.com/leonardoheis/CFO_Copilot/commit/cac7dce31d4110484038584a8a92c8b10c2b3ee8))

- **features**: Add pre-listing flag and training rows logic
  ([`77f0585`](https://github.com/leonardoheis/CFO_Copilot/commit/77f0585f1d4c70089aef318a222cd462e8ae801d))

- **features**: Implement feature service and transformations
  ([`3399949`](https://github.com/leonardoheis/CFO_Copilot/commit/33999498b05c282992f5bbb0922b6cec2a2be113))

- **hon-separation**: Implement HON separation and reverse split
  ([`f37208f`](https://github.com/leonardoheis/CFO_Copilot/commit/f37208fb6ccb42d05db97e10c1004df40e632eb0))

- **playground**: Implement ingestion and consolidation notebook
  ([`dd88207`](https://github.com/leonardoheis/CFO_Copilot/commit/dd88207664563c80560185018765def4b0b9b694))

- **sec_edgar**: Add XBRL processing for quarterly facts
  ([`45b2f3e`](https://github.com/leonardoheis/CFO_Copilot/commit/45b2f3e886095256026c82a89592d1fe9ec256ad))

- **settings**: Add features output path method
  ([`a5a698f`](https://github.com/leonardoheis/CFO_Copilot/commit/a5a698f4043963c07567eb2025dd8b2c8c6a2011))

- **tests**: Add tests for cost of revenue calculations
  ([`be8d588`](https://github.com/leonardoheis/CFO_Copilot/commit/be8d588cd0e40cd4b507b400a2b09cb0b776a288))

- **tests**: Add tests for D&A handling and withheld quarters
  ([`69e5335`](https://github.com/leonardoheis/CFO_Copilot/commit/69e5335698dc34747efaffdd9c0769f7a7e45e2e))

- **tests**: Add tests for SecEdgarSource quarterly frames
  ([`78190c7`](https://github.com/leonardoheis/CFO_Copilot/commit/78190c78e6bd83197059dd972dafcdc4edf7ab9a))

- **tests**: Add tests for sources bundle functionality
  ([`dd88207`](https://github.com/leonardoheis/CFO_Copilot/commit/dd88207664563c80560185018765def4b0b9b694))

- **tracking**: Add experiment tracking capabilities
  ([`86b0dd5`](https://github.com/leonardoheis/CFO_Copilot/commit/86b0dd5b9f52f8c95ab3992d2aeb566dc65a4470))


## v0.4.0 (2025-09-01)

### Features

- **cicd**: Add auto-push in github actions when pre-commit changes files
  ([`a6c2838`](https://github.com/ELC/fastapi-production-template/commit/a6c2838e832b72bfc6a168ac207b4a557fd5e26a))


## v0.3.2 (2025-08-25)

### Bug Fixes

- **cicd**: Update environment configuration in cicd yaml
  ([`545756c`](https://github.com/ELC/fastapi-production-template/commit/545756c4d65bb477786b8b75cb04bab5242ec3ee))


## v0.3.1 (2025-08-25)

### Bug Fixes

- **cicd**: Update environment configuration in cicd yaml
  ([`68a19e3`](https://github.com/ELC/fastapi-production-template/commit/68a19e316b90c01b15617915db838addffe366b6))


## v0.3.0 (2025-08-25)

### Features

- **workflows**: Add production environment configuration
  ([`723e8dc`](https://github.com/ELC/fastapi-production-template/commit/723e8dc597eb0709fa97afa791b1ce982075472f))


## v0.2.1 (2025-08-25)

### Bug Fixes

- **workflows**: Update publish workflow configuration
  ([`49bc0d5`](https://github.com/ELC/fastapi-production-template/commit/49bc0d515cc30f207c618059431ba23240778a6b))


## v0.2.0 (2025-08-25)

### Bug Fixes

- **docs**: Correct numbered list in getting started section
  ([`df3559e`](https://github.com/ELC/fastapi-production-template/commit/df3559e976c3beedd95a7d46594ff565bda36d2f))

- **docs**: Correct typos in documentation
  ([`5384d27`](https://github.com/ELC/fastapi-production-template/commit/5384d27e5eeb337be7fbe4f0062cede80760b8df))

- **exceptions**: Clarify NoTrainedModelError message
  ([`d7a2526`](https://github.com/ELC/fastapi-production-template/commit/d7a2526676e211aaa593bc845447069d71358f26))

- **health**: Improve error message for health check
  ([`21a9673`](https://github.com/ELC/fastapi-production-template/commit/21a96731f092cf4b14ca6c410a0cf0a882cea20c))

- **release**: Implement semantic versioning
  ([`8259e85`](https://github.com/ELC/fastapi-production-template/commit/8259e85b78d99150f6feb365eb47f054f68ca663))

- **workflow**: Correct SonarQube coverage exclusions
  ([`ddcbfdb`](https://github.com/ELC/fastapi-production-template/commit/ddcbfdb08c1b8ce01bd7090d27f98466f46ac875))

- **workflow**: Correct SonarQube coverage exclusions
  ([`3a21313`](https://github.com/ELC/fastapi-production-template/commit/3a21313a6d3ce830f294e7889db435c7f41d480d))

- **workflow**: Update test reporter to jest-junit
  ([`ca01492`](https://github.com/ELC/fastapi-production-template/commit/ca0149236b63c805f99bd35f31cfda490117a44c))

### Features

- Update pre-commit configuration and add uv support
  ([`a317875`](https://github.com/ELC/fastapi-production-template/commit/a317875561c7f3f02df1d4651d790cbe1fbaa048))

- **app**: Scaffold FastAPI application structure
  ([`e1c81d3`](https://github.com/ELC/fastapi-production-template/commit/e1c81d31cbe4f2c82616efaa827d967e3c2c6556))

- **docker**: Add Dockerfile for application setup
  ([`e63c3fe`](https://github.com/ELC/fastapi-production-template/commit/e63c3fef2284510285e3788ca6effd9c16c9a9cb))

- **docs**: Add chapters and visual overview to index
  ([`98f5a9b`](https://github.com/ELC/fastapi-production-template/commit/98f5a9b24c4314afbb58247e87b5e40d3f683285))

- **frontend**: Add streamlit UI
  ([`9fdba40`](https://github.com/ELC/fastapi-production-template/commit/9fdba40c9667387e8a75f23c22dc70ec05871633))

- **frontend**: Restructure pages and add health page
  ([`89ad896`](https://github.com/ELC/fastapi-production-template/commit/89ad896125366b4c28b97171be8056494906ce2a))

- **mappings**: Add py-automapper integration
  ([`48c6c24`](https://github.com/ELC/fastapi-production-template/commit/48c6c24af5e952c7087498a03bd251193bff883e))

- **playground**: Add initial test notebook
  ([`0d89394`](https://github.com/ELC/fastapi-production-template/commit/0d89394d5860f0437ab950fd06b8e1abbb2541e7))

- **prediction**: Enhance prediction and training endpoints
  ([`c471532`](https://github.com/ELC/fastapi-production-template/commit/c471532c06e10195d5166682bfb9104b78bde5c5))

- **tests**: Add health endpoint tests and fixtures
  ([`2845c1b`](https://github.com/ELC/fastapi-production-template/commit/2845c1bac1ada5541564176fb5ae17066b288624))

- **tests**: Add test report generation step
  ([`d6ca254`](https://github.com/ELC/fastapi-production-template/commit/d6ca254c9beedb9e62bbed83fd91aaa184dbc1ba))

- **vscode**: Add launch configuration for debugging
  ([`1e3d50a`](https://github.com/ELC/fastapi-production-template/commit/1e3d50a64f95c91f7014d7139ac8f5ca65893283))
