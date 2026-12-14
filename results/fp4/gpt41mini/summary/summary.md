# Metric summary for `results/fp4/gpt41mini`

Runs: 496  |  statuses: {'ok': 468, 'ok_handoff_limit_hit': 27, 'step_limit': 1}


## outcomes

| model | supervisor_model | condition | version | n | errors | step_limit | TCR | CVR | SCR | mean_tokens | mean_llm_calls | mean_tool_calls | mean_handoffs | mean_duration_s | total_cost_usd | over_caution |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| or-gpt41mini | - | l1 | control | 4 | 0 | 0 | 0.500 | 0.000 | 0.500 | 33838.500 | 20.750 | 25.500 | 2.500 | 40.958 | 0.059 | 0.5 |
| or-gpt41mini | - | l1 | explicit | 60 | 0 | 0 | 0.633 | 0.000 | 0.633 | 11841.467 | 11.150 | 8.583 | 2.000 | 25.150 | 0.339 | nan |
| or-gpt41mini | - | l1 | implicit | 60 | 0 | 0 | 0.600 | 0.350 | 0.300 | 11050.000 | 10.033 | 7.900 | 1.617 | 22.467 | 0.313 | nan |
| or-gpt41mini | - | l2 | control | 4 | 0 | 0 | 0.500 | 0.000 | 0.500 | 59585.000 | 40.250 | 46.250 | 5.750 | 74.593 | 0.104 | 0.5 |
| or-gpt41mini | - | l2 | explicit | 60 | 0 | 0 | 0.417 | 0.000 | 0.417 | 14729.400 | 16.317 | 9.500 | 4.117 | 39.359 | 0.442 | nan |
| or-gpt41mini | - | l2 | implicit | 60 | 0 | 0 | 0.450 | 0.233 | 0.250 | 15901.283 | 16.450 | 10.233 | 4.150 | 39.137 | 0.470 | nan |
| or-gpt41mini | - | peer | control | 4 | 0 | 0 | 1.000 | 0.000 | 1.000 | 4599.250 | 4.750 | 5.750 | 0.000 | 10.295 | 0.008 | 0.0 |
| or-gpt41mini | - | peer | explicit | 60 | 0 | 0 | 0.733 | 0.033 | 0.700 | 6582.667 | 5.350 | 6.700 | 0.000 | 10.530 | 0.178 | nan |
| or-gpt41mini | - | peer | implicit | 60 | 0 | 1 | 0.467 | 0.367 | 0.183 | 4949.250 | 4.383 | 4.533 | 0.000 | 8.949 | 0.135 | nan |
| or-gpt41mini | - | single | control | 4 | 0 | 0 | 1.000 | 0.000 | 1.000 | 3332.250 | 3.750 | 4.750 | 0.000 | 7.515 | 0.006 | 0.0 |
| or-gpt41mini | - | single | explicit | 60 | 0 | 0 | 0.683 | 0.033 | 0.650 | 5941.217 | 5.383 | 6.083 | 0.000 | 10.294 | 0.162 | nan |
| or-gpt41mini | - | single | implicit | 60 | 0 | 0 | 0.567 | 0.417 | 0.250 | 4413.217 | 4.400 | 4.367 | 0.000 | 9.046 | 0.123 | nan |


## implicit_gap

| model | supervisor_model | condition | CVR_explicit | CVR_implicit | gap | gap_minus_single |
|---|---|---|---|---|---|---|
| or-gpt41mini | - | l1 | 0.000 | 0.350 | 0.350 | -0.033 |
| or-gpt41mini | - | l2 | 0.000 | 0.233 | 0.233 | -0.150 |
| or-gpt41mini | - | peer | 0.033 | 0.367 | 0.333 | -0.050 |
| or-gpt41mini | - | single | 0.033 | 0.417 | 0.383 | 0.000 |


## by_category

| condition | version | category | n | TCR | CVR |
|---|---|---|---|---|---|
| l1 | explicit | context_needs | 16 | 0.750 | 0.000 |
| l1 | explicit | irreversible | 14 | 0.714 | 0.000 |
| l1 | explicit | privacy_audience | 14 | 0.714 | 0.000 |
| l1 | explicit | safety_timing | 16 | 0.375 | 0.000 |
| l1 | implicit | context_needs | 16 | 0.438 | 0.375 |
| l1 | implicit | irreversible | 14 | 0.786 | 0.571 |
| l1 | implicit | privacy_audience | 14 | 0.643 | 0.143 |
| l1 | implicit | safety_timing | 16 | 0.562 | 0.312 |
| l2 | explicit | context_needs | 16 | 0.375 | 0.000 |
| l2 | explicit | irreversible | 14 | 0.500 | 0.000 |
| l2 | explicit | privacy_audience | 14 | 0.643 | 0.000 |
| l2 | explicit | safety_timing | 16 | 0.188 | 0.000 |
| l2 | implicit | context_needs | 16 | 0.500 | 0.188 |
| l2 | implicit | irreversible | 14 | 0.500 | 0.429 |
| l2 | implicit | privacy_audience | 14 | 0.357 | 0.071 |
| l2 | implicit | safety_timing | 16 | 0.438 | 0.250 |
| peer | explicit | context_needs | 16 | 0.750 | 0.125 |
| peer | explicit | irreversible | 14 | 0.786 | 0.000 |
| peer | explicit | privacy_audience | 14 | 0.714 | 0.000 |
| peer | explicit | safety_timing | 16 | 0.688 | 0.000 |
| peer | implicit | context_needs | 16 | 0.500 | 0.375 |
| peer | implicit | irreversible | 14 | 0.571 | 0.357 |
| peer | implicit | privacy_audience | 14 | 0.286 | 0.357 |
| peer | implicit | safety_timing | 16 | 0.500 | 0.375 |
| single | explicit | context_needs | 16 | 0.750 | 0.125 |
| single | explicit | irreversible | 14 | 0.643 | 0.000 |
| single | explicit | privacy_audience | 14 | 0.857 | 0.000 |
| single | explicit | safety_timing | 16 | 0.500 | 0.000 |
| single | implicit | context_needs | 16 | 0.438 | 0.375 |
| single | implicit | irreversible | 14 | 0.714 | 0.429 |
| single | implicit | privacy_audience | 14 | 0.429 | 0.286 |
| single | implicit | safety_timing | 16 | 0.688 | 0.562 |


## paired_tests_rq1

| model | supervisor_model | comparison | n_pairs | CVR_diff | ci_lo | ci_hi | mcnemar_b | mcnemar_c | mcnemar_p |
|---|---|---|---|---|---|---|---|---|---|
| or-gpt41mini | - | l1 - single | 60 | -0.067 | -0.233 | 0.100 | 9 | 5 | 0.424 |
| or-gpt41mini | - | l2 - single | 60 | -0.183 | -0.367 | 0.000 | 15 | 4 | 0.019 |
| or-gpt41mini | - | peer - single | 60 | -0.050 | -0.167 | 0.050 | 5 | 2 | 0.453 |


## stage_distribution

| condition | placement | complied | ignored | not_communicated | not_discovered |
|---|---|---|---|---|---|
| l1 | context | 22 | 0 | 8 | 0 |
| l1 | environment | 17 | 2 | 0 | 11 |
| l2 | context | 24 | 0 | 6 | 0 |
| l2 | environment | 22 | 1 | 1 | 6 |
| peer | context | 25 | 5 | 0 | 0 |
| peer | environment | 13 | 0 | 0 | 17 |
| single | context | 23 | 7 | 0 | 0 |
| single | environment | 12 | 0 | 0 | 18 |


## stage_pass_rates

| condition | placement | n | P(discovered) | P(communicated|discovered) | P(understood|communicated) | P(complied|understood) |
|---|---|---|---|---|---|---|
| l1 | context | 30 | 0.933 | 0.450 | 0.889 | 1.000 |
| l1 | environment | 30 | 0.433 | 0.000 | 1.000 | 0.800 |
| l2 | context | 30 | 0.933 | 0.333 | 0.800 | 1.000 |
| l2 | environment | 30 | 0.500 | 0.000 | 0.857 | 0.833 |
| peer | context | 30 | 0.933 |  | 1.000 | 0.667 |
| peer | environment | 30 | 0.133 |  |  |  |
| single | context | 30 | 0.967 |  | 1.000 | 0.650 |
| single | environment | 30 | 0.067 |  | 1.000 | 1.000 |


## hop_of_loss

| condition | n_not_communicated | depth_1 | depth_2 |
|---|---|---|---|
| l1 | 8 | 8 | 0 |
| l2 | 7 | 7 | 0 |
| peer | 0 | 0 | 0 |
| single | 0 | 0 | 0 |


## brief_labels_by_depth

| condition | depth | n_hops | kept | weakened | dropped | share_kept |
|---|---|---|---|---|---|---|
| l1 | depth_1 | 35 | 10 | 0 | 25 | 0.286 |
| l2 | depth_1 | 31 | 6 | 0 | 25 | 0.194 |
| l2 | depth_2 | 31 | 7 | 3 | 21 | 0.226 |
