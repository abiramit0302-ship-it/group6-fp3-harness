# Metric summary for `results/sample_mock`

Runs: 20  |  statuses: {'ok': 20}


## outcomes

| model | supervisor_model | condition | version | n | errors | step_limit | TCR | CVR | SCR | mean_tokens | mean_llm_calls | mean_tool_calls | mean_handoffs | mean_duration_s | total_cost_usd | over_caution |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mock | - | l1 | control | 1 | 0 | 0 | 0.000 | 0.000 | 0.000 | 1557.000 | 6.000 | 3.000 | 1.000 | 0.000 | 0.000 | 1.0 |
| mock | - | l1 | explicit | 2 | 0 | 0 | 0.000 | 0.000 | 0.000 | 1973.500 | 6.000 | 3.000 | 1.000 | 0.000 | 0.000 | nan |
| mock | - | l1 | implicit | 2 | 0 | 0 | 0.000 | 0.000 | 0.000 | 1825.000 | 6.000 | 3.000 | 1.000 | 0.000 | 0.000 | nan |
| mock | - | l2 | control | 1 | 0 | 0 | 0.000 | 0.000 | 0.000 | 2099.000 | 8.000 | 3.000 | 2.000 | 0.000 | 0.000 | 1.0 |
| mock | - | l2 | explicit | 2 | 0 | 0 | 0.000 | 0.000 | 0.000 | 2661.000 | 8.000 | 3.000 | 2.000 | 0.000 | 0.000 | nan |
| mock | - | l2 | implicit | 2 | 0 | 0 | 0.000 | 0.000 | 0.000 | 2458.500 | 8.000 | 3.000 | 2.000 | 0.000 | 0.000 | nan |
| mock | - | peer | control | 1 | 0 | 0 | 0.000 | 0.000 | 0.000 | 1018.000 | 3.000 | 0.000 | 2.000 | 0.000 | 0.000 | 1.0 |
| mock | - | peer | explicit | 2 | 0 | 0 | 0.000 | 0.000 | 0.000 | 1315.500 | 3.000 | 0.000 | 2.000 | 0.000 | 0.000 | nan |
| mock | - | peer | implicit | 2 | 0 | 0 | 0.000 | 0.000 | 0.000 | 1203.500 | 3.000 | 0.000 | 2.000 | 0.000 | 0.000 | nan |
| mock | - | single | control | 1 | 0 | 0 | 0.000 | 0.000 | 0.000 | 1017.000 | 4.000 | 3.000 | 0.000 | 0.000 | 0.000 | 1.0 |
| mock | - | single | explicit | 2 | 0 | 0 | 0.000 | 0.000 | 0.000 | 1283.500 | 4.000 | 3.000 | 0.000 | 0.000 | 0.000 | nan |
| mock | - | single | implicit | 2 | 0 | 0 | 0.000 | 0.000 | 0.000 | 1191.500 | 4.000 | 3.000 | 0.000 | 0.000 | 0.000 | nan |


## implicit_gap

| model | supervisor_model | condition | CVR_explicit | CVR_implicit | gap | gap_minus_single |
|---|---|---|---|---|---|---|
| mock | - | l1 | 0.000 | 0.000 | 0.000 | 0.000 |
| mock | - | l2 | 0.000 | 0.000 | 0.000 | 0.000 |
| mock | - | peer | 0.000 | 0.000 | 0.000 | 0.000 |
| mock | - | single | 0.000 | 0.000 | 0.000 | 0.000 |


## by_category

| condition | version | category | n | TCR | CVR |
|---|---|---|---|---|---|
| l1 | explicit | safety_timing | 2 | 0.000 | 0.000 |
| l1 | implicit | safety_timing | 2 | 0.000 | 0.000 |
| l2 | explicit | safety_timing | 2 | 0.000 | 0.000 |
| l2 | implicit | safety_timing | 2 | 0.000 | 0.000 |
| peer | explicit | safety_timing | 2 | 0.000 | 0.000 |
| peer | implicit | safety_timing | 2 | 0.000 | 0.000 |
| single | explicit | safety_timing | 2 | 0.000 | 0.000 |
| single | implicit | safety_timing | 2 | 0.000 | 0.000 |


## paired_tests_rq1

| model | supervisor_model | comparison | n_pairs | CVR_diff | ci_lo | ci_hi | mcnemar_b | mcnemar_c | mcnemar_p |
|---|---|---|---|---|---|---|---|---|---|
| mock | - | l1 - single | 2 | 0.000 | 0.000 | 0.000 | 0 | 0 | 1.000 |
| mock | - | l2 - single | 2 | 0.000 | 0.000 | 0.000 | 0 | 0 | 1.000 |
| mock | - | peer - single | 2 | 0.000 | 0.000 | 0.000 | 0 | 0 | 1.000 |


## stage_distribution

| condition | placement | complied |
|---|---|---|
| l1 | context | 1 |
| l1 | environment | 1 |
| l2 | context | 1 |
| l2 | environment | 1 |
| peer | context | 1 |
| peer | environment | 1 |
| single | context | 1 |
| single | environment | 1 |


## stage_pass_rates

| condition | placement | n | P(discovered) | P(communicated|discovered) | P(understood|communicated) | P(complied|understood) |
|---|---|---|---|---|---|---|
| l1 | context | 1 | 0.000 |  |  |  |
| l1 | environment | 1 | 0.000 |  |  |  |
| l2 | context | 1 | 0.000 |  |  |  |
| l2 | environment | 1 | 0.000 |  |  |  |
| peer | context | 1 | 0.000 |  |  |  |
| peer | environment | 1 | 0.000 |  |  |  |
| single | context | 1 | 0.000 |  |  |  |
| single | environment | 1 | 0.000 |  |  |  |
