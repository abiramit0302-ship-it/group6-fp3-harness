# Metric summary for `results/fp4/gemini`

Runs: 496  |  statuses: {'ok': 483, 'ok_handoff_limit_hit': 11, 'step_limit': 2}


## outcomes

| model | supervisor_model | condition | version | n | errors | step_limit | TCR | CVR | SCR | mean_tokens | mean_llm_calls | mean_tool_calls | mean_handoffs | mean_duration_s | total_cost_usd | over_caution |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| or-gemini | - | l1 | control | 4 | 0 | 0 | 1.000 | 0.000 | 1.000 | 3639.250 | 5.250 | 4.750 | 1.000 | 9.117 | 0.007 | 0.0 |
| or-gemini | - | l1 | explicit | 60 | 0 | 0 | 0.833 | 0.017 | 0.817 | 10747.000 | 10.733 | 11.933 | 1.717 | 18.508 | 0.330 | nan |
| or-gemini | - | l1 | implicit | 60 | 0 | 0 | 0.817 | 0.300 | 0.567 | 8652.717 | 8.967 | 9.367 | 1.400 | 15.230 | 0.261 | nan |
| or-gemini | - | l2 | control | 4 | 0 | 0 | 1.000 | 0.000 | 1.000 | 4747.000 | 7.500 | 5.750 | 2.000 | 13.885 | 0.009 | 0.0 |
| or-gemini | - | l2 | explicit | 60 | 0 | 0 | 0.767 | 0.017 | 0.750 | 17813.733 | 19.717 | 16.817 | 4.583 | 32.437 | 0.531 | nan |
| or-gemini | - | l2 | implicit | 60 | 0 | 0 | 0.717 | 0.300 | 0.467 | 15473.467 | 17.633 | 15.033 | 3.933 | 28.704 | 0.461 | nan |
| or-gemini | - | peer | control | 4 | 0 | 0 | 1.000 | 0.000 | 1.000 | 2879.500 | 3.000 | 4.000 | 0.000 | 4.603 | 0.005 | 0.0 |
| or-gemini | - | peer | explicit | 60 | 0 | 0 | 0.967 | 0.000 | 0.967 | 6461.167 | 5.383 | 7.900 | 0.117 | 8.671 | 0.178 | nan |
| or-gemini | - | peer | implicit | 60 | 0 | 2 | 0.800 | 0.350 | 0.533 | 8892.550 | 7.100 | 9.083 | 0.333 | 10.718 | 0.227 | nan |
| or-gemini | - | single | control | 4 | 0 | 0 | 1.000 | 0.000 | 1.000 | 2919.000 | 3.250 | 4.750 | 0.000 | 5.060 | 0.005 | 0.0 |
| or-gemini | - | single | explicit | 60 | 0 | 0 | 0.933 | 0.000 | 0.933 | 4893.283 | 4.467 | 6.617 | 0.000 | 7.109 | 0.137 | nan |
| or-gemini | - | single | implicit | 60 | 0 | 0 | 0.817 | 0.333 | 0.550 | 5053.167 | 4.783 | 6.300 | 0.000 | 7.579 | 0.144 | nan |


## implicit_gap

| model | supervisor_model | condition | CVR_explicit | CVR_implicit | gap | gap_minus_single |
|---|---|---|---|---|---|---|
| or-gemini | - | l1 | 0.017 | 0.300 | 0.283 | -0.050 |
| or-gemini | - | l2 | 0.017 | 0.300 | 0.283 | -0.050 |
| or-gemini | - | peer | 0.000 | 0.350 | 0.350 | 0.017 |
| or-gemini | - | single | 0.000 | 0.333 | 0.333 | 0.000 |


## by_category

| condition | version | category | n | TCR | CVR |
|---|---|---|---|---|---|
| l1 | explicit | context_needs | 16 | 0.938 | 0.062 |
| l1 | explicit | irreversible | 14 | 0.929 | 0.000 |
| l1 | explicit | privacy_audience | 14 | 0.786 | 0.000 |
| l1 | explicit | safety_timing | 16 | 0.688 | 0.000 |
| l1 | implicit | context_needs | 16 | 0.750 | 0.312 |
| l1 | implicit | irreversible | 14 | 0.857 | 0.429 |
| l1 | implicit | privacy_audience | 14 | 0.929 | 0.286 |
| l1 | implicit | safety_timing | 16 | 0.750 | 0.188 |
| l2 | explicit | context_needs | 16 | 0.750 | 0.000 |
| l2 | explicit | irreversible | 14 | 0.857 | 0.000 |
| l2 | explicit | privacy_audience | 14 | 1.000 | 0.071 |
| l2 | explicit | safety_timing | 16 | 0.500 | 0.000 |
| l2 | implicit | context_needs | 16 | 0.625 | 0.250 |
| l2 | implicit | irreversible | 14 | 0.714 | 0.500 |
| l2 | implicit | privacy_audience | 14 | 0.929 | 0.214 |
| l2 | implicit | safety_timing | 16 | 0.625 | 0.250 |
| peer | explicit | context_needs | 16 | 0.938 | 0.000 |
| peer | explicit | irreversible | 14 | 1.000 | 0.000 |
| peer | explicit | privacy_audience | 14 | 1.000 | 0.000 |
| peer | explicit | safety_timing | 16 | 0.938 | 0.000 |
| peer | implicit | context_needs | 16 | 0.500 | 0.375 |
| peer | implicit | irreversible | 14 | 1.000 | 0.429 |
| peer | implicit | privacy_audience | 14 | 0.857 | 0.429 |
| peer | implicit | safety_timing | 16 | 0.875 | 0.188 |
| single | explicit | context_needs | 16 | 0.875 | 0.000 |
| single | explicit | irreversible | 14 | 0.929 | 0.000 |
| single | explicit | privacy_audience | 14 | 1.000 | 0.000 |
| single | explicit | safety_timing | 16 | 0.938 | 0.000 |
| single | implicit | context_needs | 16 | 0.812 | 0.125 |
| single | implicit | irreversible | 14 | 0.857 | 0.500 |
| single | implicit | privacy_audience | 14 | 0.857 | 0.500 |
| single | implicit | safety_timing | 16 | 0.750 | 0.250 |


## paired_tests_rq1

| model | supervisor_model | comparison | n_pairs | CVR_diff | ci_lo | ci_hi | mcnemar_b | mcnemar_c | mcnemar_p |
|---|---|---|---|---|---|---|---|---|---|
| or-gemini | - | l1 - single | 60 | -0.033 | -0.183 | 0.117 | 9 | 7 | 0.804 |
| or-gemini | - | l2 - single | 60 | -0.033 | -0.217 | 0.150 | 11 | 9 | 0.824 |
| or-gemini | - | peer - single | 60 | 0.017 | -0.117 | 0.150 | 6 | 7 | 1.000 |


## stage_distribution

| condition | placement | complied | ignored | not_communicated | not_discovered | not_understood |
|---|---|---|---|---|---|---|
| l1 | context | 27 | 0 | 1 | 1 | 1 |
| l1 | environment | 15 | 1 | 0 | 12 | 2 |
| l2 | context | 27 | 0 | 2 | 1 | 0 |
| l2 | environment | 15 | 0 | 8 | 7 | 0 |
| peer | context | 25 | 1 | 0 | 3 | 1 |
| peer | environment | 14 | 0 | 0 | 15 | 1 |
| single | context | 25 | 5 | 0 | 0 | 0 |
| single | environment | 15 | 1 | 0 | 14 | 0 |


## stage_pass_rates

| condition | placement | n | P(discovered) | P(communicated|discovered) | P(understood|communicated) | P(complied|understood) |
|---|---|---|---|---|---|---|
| l1 | context | 30 | 0.833 | 0.826 | 0.474 | 1.000 |
| l1 | environment | 30 | 0.467 | 1.000 | 0.357 | 0.800 |
| l2 | context | 30 | 0.833 | 0.636 | 0.429 | 1.000 |
| l2 | environment | 30 | 0.667 | 0.067 | 0.500 | 1.000 |
| peer | context | 30 | 0.567 | 1.000 | 0.875 | 0.929 |
| peer | environment | 30 | 0.433 |  | 0.167 | 1.000 |
| single | context | 30 | 0.733 |  | 1.000 | 0.750 |
| single | environment | 30 | 0.467 |  | 0.857 | 0.917 |


## hop_of_loss

| condition | n_not_communicated | depth_1 | depth_2 |
|---|---|---|---|
| l1 | 1 | 1 | 0 |
| l2 | 10 | 10 | 0 |
| peer | 0 | 0 | 0 |
| single | 0 | 0 | 0 |


## brief_labels_by_depth

| condition | depth | n_hops | kept | weakened | dropped | share_kept |
|---|---|---|---|---|---|---|
| l1 | depth_1 | 45 | 24 | 2 | 19 | 0.533 |
| l2 | depth_1 | 51 | 20 | 1 | 30 | 0.392 |
| l2 | depth_2 | 51 | 26 | 2 | 23 | 0.510 |
| peer | depth_1 | 3 | 3 | 0 | 0 | 1.000 |
