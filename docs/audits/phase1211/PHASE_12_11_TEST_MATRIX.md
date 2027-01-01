# Test matrix
- A preservation: test_a_preservation
- B movement and boundary: test_b_movement_and_boundaries
- C visibility and expiry: test_c_visibility_and_expiry
- D ordered dependencies: test_d_dependency_chain
- E cycle and missing dependency: test_e_cycle_and_missing_dependencies_block
- F knowledge filtering: test_f_post_cutoff_rule_is_not_influential, test_versioned_rule_catalog_is_cut_off_at_knowledge_time
- G unknown coverage: test_g_unknown_coverage_blocks_or_is_explicitly_partial
- H replay and authority: test_h_replay_uses_original_inputs_and_authority, test_replay_binds_events_even_after_clock_rollback
- I independent observation: test_i_factual_observation_is_separate, test_causal_scene_browser_projection_replays_and_observes
- Trigger result: test_trigger_uses_visibility_result_not_rule_execution
- UI selection: test_workspace_persists_scene_request_without_network and the local browser integration test
- Conflicts and late authority: test_conflict_and_late_authority_block

Unit tests use the production scene planner and compositor with deterministic pixels. The integration test uses real Chromium against a loopback fixture and an accelerated test clock. No external factual observation was performed.
