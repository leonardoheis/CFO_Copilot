# Leaderboard point selection (CS1)

[Acceptance criteria](../specs/leaderboard-point-selection.md)

1. Reproduce unrelated and mixed interval levels through `task_scores` in
   `tests/playground/test_model_comparison.py`. Select the requested runs
   and collapse interval copies in `src/app/playground/model_comparison.py`.
2. Test conflicting point values and absent selections before adding
   validation. Preserve missing predictions and legacy NB02 rows.
3. Compare the saved NB02–NB05 scores and both rendered HTML pages before
   and after the change. Run `uv run poe check`.
