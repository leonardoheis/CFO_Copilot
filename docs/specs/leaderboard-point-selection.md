# Leaderboard point selection (CS1)

The leaderboard must score only the requested model and run pairs. A
selected forecast with an 80% interval disappeared when an unrelated run
introduced a 50% interval. Both forecasts are valid independently.

- Count each point forecast once across interval levels, even when levels
  differ across models or origins. Preserve missing predictions.
- Keep protocol, history, target, horizon, company and origin distinct.
  Reject conflicting point values for the same forecast and identify
  requested models missing from their selected runs.
- Keep the NB02 convention for records without a run ID. Preserve existing
  scores and rankings for the saved NB02–NB05 results.

Training, interval scoring and publication are outside this change.
