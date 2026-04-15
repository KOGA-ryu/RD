CREATE TABLE IF NOT EXISTS import_runs (
    import_batch_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    input_path TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    failure_reason TEXT,
    stage_failed TEXT,
    files_discovered INTEGER NOT NULL DEFAULT 0,
    rows_parsed INTEGER NOT NULL DEFAULT 0,
    rows_valid INTEGER NOT NULL DEFAULT 0,
    rows_invalid INTEGER NOT NULL DEFAULT 0,
    rows_inserted INTEGER NOT NULL DEFAULT 0,
    rows_duplicates_skipped INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS price_bars (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    ts TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume INTEGER NOT NULL,
    source TEXT NOT NULL,
    import_batch_id TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    FOREIGN KEY (import_batch_id) REFERENCES import_runs(import_batch_id)
);

CREATE TABLE IF NOT EXISTS rejected_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    import_batch_id TEXT NOT NULL,
    ticker TEXT NOT NULL,
    file_path TEXT NOT NULL,
    raw_row_json TEXT NOT NULL,
    issues_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (import_batch_id) REFERENCES import_runs(import_batch_id)
);

CREATE TABLE IF NOT EXISTS registry_entries (
    typed_id TEXT PRIMARY KEY,
    object_class TEXT NOT NULL,
    id_family TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    direct_parent_map_json TEXT NOT NULL,
    manifest_version TEXT NOT NULL,
    fingerprint_map_json TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    runtime_json TEXT NOT NULL,
    entry_created_at TEXT NOT NULL,
    entry_updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS parent_edges (
    child_typed_id TEXT NOT NULL,
    parent_role TEXT NOT NULL,
    parent_typed_id TEXT NOT NULL,
    PRIMARY KEY (child_typed_id, parent_role)
);

CREATE TABLE IF NOT EXISTS materialization_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    typed_id TEXT NOT NULL,
    materialization_state TEXT NOT NULL,
    storage_references_json TEXT NOT NULL,
    materialized_at TEXT NOT NULL,
    producer_run_id TEXT,
    code_version TEXT,
    environment_reference TEXT
);

CREATE TABLE IF NOT EXISTS feature_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feature_set_id TEXT NOT NULL,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    as_of_ts TEXT NOT NULL,
    feature_window_start_ts TEXT NOT NULL,
    feature_window_end_ts TEXT NOT NULL,
    feature_spec_id TEXT NOT NULL,
    feature_spec_version TEXT NOT NULL,
    close_lag_1 REAL NOT NULL,
    close_lag_5 REAL NOT NULL,
    return_1 REAL NOT NULL,
    return_5 REAL NOT NULL,
    rolling_mean_5 REAL NOT NULL,
    rolling_std_5 REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS label_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label_set_id TEXT NOT NULL,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    as_of_ts TEXT NOT NULL,
    label_window_start_ts TEXT NOT NULL,
    label_window_end_ts TEXT NOT NULL,
    label_spec_id TEXT NOT NULL,
    label_spec_version TEXT NOT NULL,
    forward_return_5 REAL,
    forward_return_20 REAL,
    action_hold_monthly_return REAL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS dataset_primary_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_build_id TEXT NOT NULL,
    observation_id TEXT NOT NULL,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    as_of_ts TEXT NOT NULL,
    label_window_start_ts TEXT NOT NULL,
    label_window_end_ts TEXT NOT NULL,
    f__close_lag_1 REAL NOT NULL,
    f__close_lag_5 REAL NOT NULL,
    f__return_1 REAL NOT NULL,
    f__return_5 REAL NOT NULL,
    f__rolling_mean_5 REAL NOT NULL,
    f__rolling_std_5 REAL NOT NULL,
    y__forward_return_5 REAL,
    y__forward_return_20 REAL,
    y__action_hold_monthly_return REAL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS dataset_fold_memberships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_build_id TEXT NOT NULL,
    observation_id TEXT NOT NULL,
    fold_id TEXT NOT NULL,
    split_name TEXT NOT NULL,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    as_of_ts TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS training_runs (
    training_run_id TEXT PRIMARY KEY,
    dataset_build_id TEXT NOT NULL,
    training_spec_id TEXT NOT NULL,
    training_spec_version TEXT NOT NULL,
    executed_fold_list_json TEXT NOT NULL,
    target_column_list_json TEXT NOT NULL,
    feature_column_list_json TEXT NOT NULL,
    sample_weight_column TEXT,
    group_column TEXT,
    algorithm_family TEXT NOT NULL,
    implementation_library TEXT NOT NULL,
    implementation_version TEXT NOT NULL,
    fold_execution_mode TEXT NOT NULL,
    refit_policy TEXT NOT NULL,
    random_seed_policy TEXT NOT NULL,
    determinism_mode TEXT NOT NULL,
    train_transform_chain_json TEXT NOT NULL,
    selection_metric TEXT NOT NULL,
    metric_list_json TEXT NOT NULL,
    row_count_by_fold_and_split_json TEXT NOT NULL,
    dropped_row_count_by_fold_and_reason_json TEXT NOT NULL,
    model_artifact_ids_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    code_version TEXT,
    environment_reference TEXT,
    hardware_profile TEXT,
    run_started_at TEXT NOT NULL,
    run_completed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS training_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    training_run_id TEXT NOT NULL,
    fold_id TEXT NOT NULL,
    split_name TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS model_artifacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_artifact_id TEXT NOT NULL,
    training_run_id TEXT NOT NULL,
    dataset_build_id TEXT NOT NULL,
    training_spec_id TEXT NOT NULL,
    fold_id TEXT NOT NULL,
    model_role TEXT NOT NULL,
    target_column_list_json TEXT NOT NULL,
    feature_column_list_json TEXT NOT NULL,
    artifact_format TEXT NOT NULL,
    artifact_hash TEXT NOT NULL,
    fitted_transform_chain_json TEXT NOT NULL,
    selected_hyperparameters_json TEXT NOT NULL,
    fit_split_names_json TEXT NOT NULL,
    selection_metric_value REAL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS prediction_runs (
    prediction_run_id TEXT PRIMARY KEY,
    model_artifact_id TEXT,
    dataset_build_id TEXT,
    prediction_spec_id TEXT NOT NULL,
    prediction_spec_version TEXT NOT NULL,
    prediction_source_family TEXT NOT NULL DEFAULT 'trained_model',
    score_semantics TEXT NOT NULL DEFAULT 'regression_forward_return',
    market_data_parent_id TEXT,
    rule_baseline_recipe TEXT,
    benchmark_symbol TEXT,
    basket_target_count INTEGER,
    price_basis_truth TEXT,
    temporal_evaluation_mode TEXT,
    prediction_stage_family TEXT,
    prediction_artifact_role TEXT,
    source_prediction_artifact_id TEXT,
    selected_fold_list_json TEXT NOT NULL,
    selected_split_list_json TEXT NOT NULL,
    feature_column_list_json TEXT NOT NULL,
    output_column_list_json TEXT NOT NULL,
    row_count_by_fold_and_split_json TEXT NOT NULL,
    excluded_membership_count_total INTEGER NOT NULL,
    excluded_membership_count_by_reason_json TEXT NOT NULL,
    prediction_artifact_ids_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    code_version TEXT,
    environment_reference TEXT,
    run_started_at TEXT NOT NULL,
    run_completed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS prediction_artifacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prediction_artifact_id TEXT NOT NULL,
    prediction_run_id TEXT NOT NULL,
    model_artifact_id TEXT,
    training_run_id TEXT,
    dataset_build_id TEXT,
    market_data_parent_id TEXT,
    prediction_spec_id TEXT NOT NULL,
    prediction_spec_version TEXT NOT NULL,
    prediction_source_family TEXT NOT NULL DEFAULT 'trained_model',
    score_semantics TEXT NOT NULL DEFAULT 'regression_forward_return',
    rule_baseline_recipe TEXT,
    benchmark_symbol TEXT,
    basket_target_count INTEGER,
    price_basis_truth TEXT,
    temporal_evaluation_mode TEXT,
    prediction_stage_family TEXT,
    prediction_artifact_role TEXT,
    source_prediction_artifact_id TEXT,
    model_role TEXT NOT NULL,
    input_membership_selector_json TEXT NOT NULL,
    feature_column_list_json TEXT NOT NULL,
    output_column_list_json TEXT NOT NULL,
    class_ordering TEXT,
    missing_input_policy TEXT NOT NULL,
    deployability_policy TEXT NOT NULL,
    determinism_mode TEXT NOT NULL,
    row_count_total INTEGER NOT NULL,
    row_count_by_fold_and_split_json TEXT NOT NULL,
    excluded_membership_count_total INTEGER NOT NULL,
    excluded_membership_count_by_reason_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS prediction_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prediction_artifact_id TEXT NOT NULL,
    prediction_run_id TEXT NOT NULL,
    model_artifact_id TEXT,
    training_run_id TEXT,
    dataset_build_id TEXT,
    observation_id TEXT NOT NULL,
    fold_id TEXT NOT NULL,
    split_name TEXT NOT NULL,
    source_fold_id TEXT,
    source_training_run_id TEXT,
    source_prediction_artifact_id TEXT,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    as_of_ts TEXT NOT NULL,
    decision_ts TEXT NOT NULL,
    prediction_available_ts TEXT,
    pred__forward_return_5 REAL,
    pred__forward_return_20 REAL,
    pred__action_hold_monthly_return REAL,
    rank__momentum_score REAL,
    regime__benchmark_trend_gate INTEGER,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS simulation_runs (
    simulation_run_id TEXT PRIMARY KEY,
    prediction_artifact_id TEXT NOT NULL,
    prediction_run_id TEXT NOT NULL,
    model_artifact_id TEXT,
    training_run_id TEXT,
    dataset_build_id TEXT,
    simulation_spec_id TEXT NOT NULL,
    simulation_spec_version TEXT NOT NULL,
    canonical_bar_set_id TEXT NOT NULL,
    market_data_parent_id TEXT,
    input_row_selector_json TEXT NOT NULL,
    fold_handling_mode TEXT NOT NULL,
    capital_reset_policy TEXT NOT NULL,
    prediction_column_list_json TEXT NOT NULL,
    prediction_source_family TEXT,
    score_semantics TEXT,
    action_timing_policy TEXT NOT NULL,
    decision_rule_family TEXT NOT NULL,
    sizing_policy_json TEXT NOT NULL,
    order_model TEXT NOT NULL,
    fill_model TEXT NOT NULL,
    fee_model TEXT NOT NULL,
    slippage_model TEXT NOT NULL,
    mark_price_policy TEXT NOT NULL,
    missing_market_data_policy TEXT NOT NULL,
    determinism_mode TEXT NOT NULL,
    portfolio_base_currency TEXT NOT NULL,
    initial_capital REAL NOT NULL,
    leverage_policy TEXT NOT NULL,
    shorting_policy TEXT NOT NULL,
    row_count_input INTEGER NOT NULL,
    row_count_selected INTEGER NOT NULL,
    row_count_selected_by_fold_and_split_json TEXT NOT NULL,
    excluded_row_count_total INTEGER NOT NULL,
    excluded_row_count_by_reason_json TEXT NOT NULL,
    decision_count_total INTEGER NOT NULL,
    order_count_total INTEGER NOT NULL,
    rejected_order_count_total INTEGER NOT NULL,
    fill_count_total INTEGER NOT NULL,
    trade_count_total INTEGER NOT NULL,
    benchmark_symbol TEXT,
    basket_target_count INTEGER,
    price_basis_truth TEXT,
    temporal_evaluation_mode TEXT,
    portfolio_start_ts TEXT NOT NULL,
    portfolio_end_ts TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    code_version TEXT,
    environment_reference TEXT,
    run_started_at TEXT NOT NULL,
    run_completed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS simulation_summary_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_run_id TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS simulation_decision_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_run_id TEXT NOT NULL,
    decision_id TEXT NOT NULL,
    origin_type TEXT NOT NULL,
    origin_observation_id TEXT,
    origin_fold_id TEXT,
    origin_split_name TEXT,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    decision_ts TEXT NOT NULL,
    first_actionable_ts TEXT NOT NULL,
    intended_side TEXT NOT NULL,
    intended_quantity REAL NOT NULL,
    suppression_reason TEXT
);

CREATE TABLE IF NOT EXISTS simulation_fill_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_run_id TEXT NOT NULL,
    fill_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    decision_id TEXT NOT NULL,
    origin_type TEXT NOT NULL,
    origin_observation_id TEXT,
    origin_fold_id TEXT,
    origin_split_name TEXT,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    fill_ts TEXT NOT NULL,
    side TEXT NOT NULL,
    fill_price REAL NOT NULL,
    fill_quantity REAL NOT NULL,
    fill_notional REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS simulation_position_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_run_id TEXT NOT NULL,
    event_ts TEXT NOT NULL,
    ticker TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    quantity REAL NOT NULL,
    market_price REAL NOT NULL,
    position_value REAL NOT NULL,
    cash_balance REAL NOT NULL,
    equity REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS execution_accounts (
    account_alias TEXT PRIMARY KEY,
    broker TEXT NOT NULL,
    execution_environment TEXT NOT NULL,
    base_currency TEXT NOT NULL,
    initial_cash_usd REAL NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS execution_account_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    execution_account_snapshot_id TEXT NOT NULL,
    execution_run_id TEXT NOT NULL,
    account_alias TEXT NOT NULL,
    broker TEXT NOT NULL,
    snapshot_phase TEXT NOT NULL,
    broker_account_id TEXT,
    observed_ts TEXT NOT NULL,
    cash_usd REAL,
    buying_power_usd REAL,
    open_order_count INTEGER NOT NULL,
    positions_json TEXT NOT NULL,
    open_orders_json TEXT NOT NULL,
    account_raw_json TEXT NOT NULL,
    content_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS execution_instrument_mappings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    broker TEXT NOT NULL,
    symbol TEXT NOT NULL,
    asset_class TEXT NOT NULL,
    broker_symbol TEXT NOT NULL,
    conid TEXT NOT NULL,
    mapping_status TEXT NOT NULL,
    resolved_at TEXT NOT NULL,
    instrument_raw_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS execution_runs (
    execution_run_id TEXT PRIMARY KEY,
    prediction_artifact_id TEXT NOT NULL,
    simulation_run_id TEXT,
    account_alias TEXT NOT NULL,
    broker TEXT NOT NULL,
    execution_environment TEXT NOT NULL,
    decision_ts TEXT NOT NULL,
    action_ts TEXT NOT NULL,
    planning_reference_ts TEXT NOT NULL,
    planning_reference_price_basis TEXT NOT NULL,
    strategy_family TEXT NOT NULL,
    strategy_variant TEXT NOT NULL,
    score_semantics TEXT NOT NULL,
    basket_target_count INTEGER,
    intent_count_total INTEGER NOT NULL,
    blocked_intent_count_total INTEGER NOT NULL,
    submission_status TEXT NOT NULL,
    reconciliation_status TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS target_portfolio_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    execution_run_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    selection_rank INTEGER,
    target_weight REAL NOT NULL,
    planning_reference_price REAL NOT NULL,
    target_qty INTEGER NOT NULL,
    current_qty INTEGER NOT NULL,
    delta_qty INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS order_intents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_intent_id TEXT NOT NULL,
    execution_run_id TEXT NOT NULL,
    prediction_artifact_id TEXT NOT NULL,
    simulation_run_id TEXT,
    strategy_family TEXT NOT NULL,
    strategy_variant TEXT NOT NULL,
    account_alias TEXT NOT NULL,
    broker TEXT NOT NULL,
    symbol TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    selection_rank INTEGER,
    side TEXT NOT NULL,
    qty INTEGER NOT NULL,
    order_type TEXT NOT NULL,
    time_in_force TEXT NOT NULL,
    client_order_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    decision_ts TEXT NOT NULL,
    action_ts TEXT NOT NULL,
    submit_not_before_ts TEXT NOT NULL,
    submit_deadline_ts TEXT NOT NULL,
    intent_status TEXT NOT NULL,
    intent_block_reason TEXT,
    broker_payload_json TEXT
);

CREATE TABLE IF NOT EXISTS execution_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    execution_result_id TEXT NOT NULL,
    execution_run_id TEXT NOT NULL,
    order_intent_id TEXT NOT NULL,
    broker TEXT NOT NULL,
    account_id TEXT NOT NULL,
    broker_order_id TEXT,
    client_order_id TEXT NOT NULL,
    submitted_ts TEXT NOT NULL,
    accepted_ts TEXT,
    last_update_ts TEXT NOT NULL,
    terminal_ts TEXT,
    execution_status TEXT NOT NULL,
    rejection_origin TEXT,
    rejection_code TEXT,
    rejection_message TEXT,
    requested_qty INTEGER NOT NULL,
    filled_qty INTEGER NOT NULL,
    filled_avg_price REAL,
    filled_notional_usd REAL,
    broker_raw_json TEXT,
    reconciliation_status TEXT NOT NULL,
    result_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS execution_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    execution_event_id TEXT NOT NULL,
    execution_result_id TEXT NOT NULL,
    execution_run_id TEXT NOT NULL,
    order_intent_id TEXT NOT NULL,
    event_ts TEXT NOT NULL,
    event_type TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    event_dedupe_key TEXT,
    event_payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS execution_fills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    execution_fill_id TEXT NOT NULL,
    execution_result_id TEXT NOT NULL,
    execution_run_id TEXT NOT NULL,
    order_intent_id TEXT NOT NULL,
    account_alias TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    fill_ts TEXT NOT NULL,
    broker_fill_id TEXT,
    fill_dedupe_key TEXT,
    fill_price REAL NOT NULL,
    fill_quantity INTEGER NOT NULL,
    fill_notional_usd REAL NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_price_bars_ticker_timeframe_ts
ON price_bars (ticker, timeframe, ts);

CREATE INDEX IF NOT EXISTS idx_import_runs_started_at_import_batch_id
ON import_runs (started_at DESC, import_batch_id DESC);

CREATE INDEX IF NOT EXISTS idx_import_runs_status_started_at_import_batch_id
ON import_runs (status, started_at DESC, import_batch_id DESC);

CREATE INDEX IF NOT EXISTS idx_rejected_rows_import_batch_id_created_at_id
ON rejected_rows (import_batch_id, created_at ASC, id ASC);

CREATE INDEX IF NOT EXISTS idx_parent_edges_parent_typed_id_child_typed_id
ON parent_edges (parent_typed_id, child_typed_id);

CREATE INDEX IF NOT EXISTS idx_materialization_records_typed_id_materialized_at
ON materialization_records (typed_id, materialized_at DESC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_feature_rows_feature_set_ticker_timeframe_as_of_ts
ON feature_rows (feature_set_id, ticker, timeframe, as_of_ts);

CREATE INDEX IF NOT EXISTS idx_feature_rows_feature_set_ticker_timeframe_as_of_ts
ON feature_rows (feature_set_id, ticker, timeframe, as_of_ts ASC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_label_rows_label_set_ticker_timeframe_as_of_ts
ON label_rows (label_set_id, ticker, timeframe, as_of_ts);

CREATE INDEX IF NOT EXISTS idx_label_rows_label_set_ticker_timeframe_as_of_ts
ON label_rows (label_set_id, ticker, timeframe, as_of_ts ASC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_dataset_primary_rows_dataset_build_observation
ON dataset_primary_rows (dataset_build_id, observation_id);

CREATE INDEX IF NOT EXISTS idx_dataset_primary_rows_dataset_build_as_of_ts_ticker
ON dataset_primary_rows (dataset_build_id, as_of_ts ASC, ticker ASC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_dataset_fold_memberships_dataset_build_observation_fold_split
ON dataset_fold_memberships (dataset_build_id, observation_id, fold_id, split_name);

CREATE INDEX IF NOT EXISTS idx_dataset_fold_memberships_dataset_build_fold_split
ON dataset_fold_memberships (dataset_build_id, fold_id, split_name, as_of_ts ASC, ticker ASC);

CREATE INDEX IF NOT EXISTS idx_training_runs_dataset_build_run_completed_at
ON training_runs (dataset_build_id, run_completed_at DESC, training_run_id DESC);

CREATE INDEX IF NOT EXISTS idx_training_runs_training_spec_run_completed_at
ON training_runs (training_spec_id, run_completed_at DESC, training_run_id DESC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_training_metrics_run_fold_split_name
ON training_metrics (training_run_id, fold_id, split_name, metric_name);

CREATE UNIQUE INDEX IF NOT EXISTS idx_model_artifacts_model_artifact_id
ON model_artifacts (model_artifact_id);

CREATE INDEX IF NOT EXISTS idx_model_artifacts_training_run_id
ON model_artifacts (training_run_id, created_at DESC, model_artifact_id DESC);

CREATE INDEX IF NOT EXISTS idx_prediction_runs_model_artifact_run_completed_at
ON prediction_runs (model_artifact_id, run_completed_at DESC, prediction_run_id DESC);

CREATE INDEX IF NOT EXISTS idx_prediction_runs_prediction_spec_run_completed_at
ON prediction_runs (prediction_spec_id, run_completed_at DESC, prediction_run_id DESC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_prediction_artifacts_prediction_artifact_id
ON prediction_artifacts (prediction_artifact_id);

CREATE INDEX IF NOT EXISTS idx_prediction_artifacts_prediction_run_id
ON prediction_artifacts (prediction_run_id, created_at DESC, prediction_artifact_id DESC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_prediction_rows_artifact_membership_key
ON prediction_rows (prediction_artifact_id, observation_id, fold_id, split_name);

CREATE INDEX IF NOT EXISTS idx_prediction_rows_artifact_fold_split_as_of_ts
ON prediction_rows (prediction_artifact_id, fold_id, split_name, as_of_ts ASC, ticker ASC, observation_id ASC);

CREATE INDEX IF NOT EXISTS idx_simulation_runs_prediction_artifact_run_completed_at
ON simulation_runs (prediction_artifact_id, run_completed_at DESC, simulation_run_id DESC);

CREATE INDEX IF NOT EXISTS idx_simulation_runs_simulation_spec_run_completed_at
ON simulation_runs (simulation_spec_id, run_completed_at DESC, simulation_run_id DESC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_simulation_summary_metrics_run_metric_name
ON simulation_summary_metrics (simulation_run_id, metric_name);

CREATE UNIQUE INDEX IF NOT EXISTS idx_simulation_decision_rows_run_decision_id
ON simulation_decision_rows (simulation_run_id, decision_id);

CREATE INDEX IF NOT EXISTS idx_simulation_decision_rows_run_decision_ts
ON simulation_decision_rows (simulation_run_id, decision_ts ASC, decision_id ASC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_simulation_fill_rows_run_fill_id
ON simulation_fill_rows (simulation_run_id, fill_id);

CREATE INDEX IF NOT EXISTS idx_simulation_fill_rows_run_fill_ts
ON simulation_fill_rows (simulation_run_id, fill_ts ASC, fill_id ASC);

CREATE INDEX IF NOT EXISTS idx_simulation_position_rows_run_event_ts
ON simulation_position_rows (simulation_run_id, event_ts ASC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_runs_execution_run_id
ON execution_runs (execution_run_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_account_snapshots_execution_account_snapshot_id
ON execution_account_snapshots (execution_account_snapshot_id);

CREATE INDEX IF NOT EXISTS idx_execution_account_snapshots_run_phase_observed_ts
ON execution_account_snapshots (execution_run_id, snapshot_phase, observed_ts ASC, execution_account_snapshot_id ASC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_target_portfolio_rows_execution_run_id_symbol
ON target_portfolio_rows (execution_run_id, symbol);

CREATE UNIQUE INDEX IF NOT EXISTS idx_order_intents_order_intent_id
ON order_intents (order_intent_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_order_intents_execution_run_id_symbol
ON order_intents (execution_run_id, symbol);

CREATE UNIQUE INDEX IF NOT EXISTS idx_order_intents_account_alias_broker_client_order_id
ON order_intents (account_alias, broker, client_order_id);

CREATE INDEX IF NOT EXISTS idx_order_intents_execution_run_id_intent_status
ON order_intents (execution_run_id, intent_status, symbol ASC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_results_execution_result_id
ON execution_results (execution_result_id);

CREATE INDEX IF NOT EXISTS idx_execution_results_execution_run_id_execution_status
ON execution_results (execution_run_id, execution_status, submitted_ts ASC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_events_execution_event_id
ON execution_events (execution_event_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_events_result_dedupe
ON execution_events (execution_result_id, event_dedupe_key);

CREATE INDEX IF NOT EXISTS idx_execution_events_execution_run_id_event_ts
ON execution_events (execution_run_id, event_ts ASC, execution_event_id ASC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_fills_execution_fill_id
ON execution_fills (execution_fill_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_fills_result_dedupe
ON execution_fills (execution_result_id, fill_dedupe_key);

CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_instrument_mappings_broker_symbol_asset_class
ON execution_instrument_mappings (broker, symbol, asset_class);

CREATE INDEX IF NOT EXISTS idx_execution_fills_account_alias_fill_ts_execution_fill_id
ON execution_fills (account_alias, fill_ts ASC, execution_fill_id ASC);
