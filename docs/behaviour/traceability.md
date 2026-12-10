# Traceability

One row per requirement in [requirements.md](../intent/requirements.md): the code that does it,
the tests that prove it, and its state. **Proved** means a named test fails if the requirement
breaks. **Gap** means nothing automated proves it yet, and says why.

`infra/scripts/check_docs.py` (run by `make test-agents` and CI) fails when a requirement has no
row here, when a named test does not exist, or when a row names no test and is not a gap. Tests
live in `backend/tests/`.

## Accounts and sign-in

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| AUTH-1 Sign-up with a confirmation link | `backend/api/auth.py`, `backend/auth/` | `test_sign_up.py::test_sign_up_verify_and_an_empty_workspace`, `test_sign_up.py::test_sign_up_says_the_same_for_a_taken_address`, `test_sign_up.py::test_a_verify_link_expires` | Proved |
| AUTH-2 First account is the admin | `backend/api/auth.py` | `test_auth.py::test_first_account_is_the_admin_and_needs_no_email_check`, `test_auth.py::test_admin_email_setting_limits_the_first_account` | Proved |
| AUTH-3 Tries limited, lockout | `backend/auth/` (rate limits) | `test_sign_up.py::test_repeated_tries_are_refused`, `test_sign_up.py::test_the_address_comes_from_the_trusted_header_only`, `test_auth.py::test_five_wrong_passwords_lock_sign_in` | Proved |
| AUTH-4 Sessions | `backend/auth/` | `test_auth.py::test_cookie_is_httponly_lax_and_host_only`, `test_auth.py::test_idle_and_old_sessions_end`, `test_auth.py::test_sign_out_everywhere` | Proved |
| AUTH-5 Two-step sign-in | `backend/auth/` | `test_auth.py::test_two_step_sign_in`, `test_auth.py::test_recovery_code_works_once`, `test_auth.py::test_totp_matches_rfc_6238_vectors` | Proved |
| AUTH-6 Password reset | `backend/api/auth.py` | `test_auth.py::test_password_reset_by_email`, `test_auth.py::test_reset_link_expires_and_ends_sessions` | Proved |
| AUTH-7 Google sign-in | `backend/auth/oidc.py` | `test_google.py::test_google_is_not_there_until_it_is_configured`, `test_google.py::test_an_address_is_only_joined_up_when_google_vouches_for_it`, `test_google.py::test_a_callback_that_did_not_start_here_is_refused` | Proved; never tried against Google itself |
| AUTH-8 Session on every route but the open set | `backend/main.py`, `backend/auth/deps.py` | `test_auth.py::test_every_route_but_health_and_sign_in_needs_a_session`, `test_auth.py::test_file_links_need_a_session` | Proved |
| AUTH-9 Cross-site writes refused | `backend/auth/` (guards) | `test_auth.py::test_requests_from_other_sites_are_refused`, `test_auth.py::test_a_write_from_another_site_without_an_origin_is_refused` | Proved |
| AUTH-10 Pause sign-up, turn an account off | `backend/api/admin.py` | `test_sign_up.py::test_admin_pauses_sign_up_and_turns_an_account_off`, `test_sign_up.py::test_a_turned_off_account_stops_searching`, `test_auth.py::test_a_turned_off_account_cannot_sign_in` | Proved |
| AUTH-11 Invite list while paused | `backend/auth/accounts.py`, `backend/api/auth.py`, `backend/api/admin.py` | `test_sign_up.py::test_while_paused_only_an_invited_address_may_sign_up`, `test_google.py::test_google_signs_up_an_invited_address_while_paused_once_it_vouches_for_it`, `test_launch_switches.py::test_the_invite_list_is_the_admins_and_refuses_an_address_with_an_account` | Proved |
| AUTH-12 Admin's Users page | `backend/api/admin.py`, `backend/auth/accounts.py`, `frontend/src/pages/AdminPage.tsx` | `test_admin_users.py::test_the_users_table_has_a_row_per_account_with_what_each_column_shows`, `test_admin_users.py::test_every_users_page_call_is_not_found_to_anyone_but_the_admin`, `test_admin_users.py::test_an_invite_keeps_the_date_it_was_added_even_when_added_again`, `test_admin_users.py::test_an_invite_made_before_dates_were_kept_still_admits_and_shows_without_one`, `test_account_delete.py::test_the_admin_account_cannot_be_deleted` | Proved for the list, the dates and the admin-only calls; the table, its search, filters, sorting, CSV and the sign-up link are browser code with no UI test runner, looked at by hand on a host stack at desktop width |
| AUTH-13 Admin's System page | `backend/api/ops.py`, `backend/api/admin.py`, `backend/main.py`, `frontend/src/pages/SystemPage.tsx` | `test_admin_system.py::test_every_system_page_tab_reads_what_it_shows_for_the_admin`, `test_admin_system.py::test_every_system_page_call_is_not_found_to_anyone_but_the_admin` | Proved for the calls behind each tab and that they are the admin's only; the page, its tabs, their descriptions and the moved cards are browser code with no UI test runner, looked at by hand on a host stack at desktop width |

## One user's data kept from another's

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| TEN-1 Row-level security on every private table | `backend/database/tenant.py`, migration `0013_rls` | `test_tenancy.py::test_every_private_table_has_a_user_and_a_policy`, `test_tenancy.py::test_no_user_in_scope_means_no_rows`, `test_tenancy.py::test_private_code_without_a_user_fails_loudly`, `test_schema.py::test_a_private_row_needs_a_user` | Proved |
| TEN-2 Another user's id is 404 | every router in `backend/api/` | `test_tenancy.py::test_another_users_ids_answer_not_found_on_every_route` | Proved |
| TEN-3 Shared facts, private lists | `backend/pipeline/matching.py`, `user_listing` | `test_tenancy.py::test_one_fetch_two_lists`, `test_tenancy.py::test_lists_hold_only_my_own`, `test_tenancy.py::test_my_unfollow_hide_and_apply_leave_your_list_alone` | Proved |
| TEN-4 Files per user | `backend/pipeline/storage.py` | `test_tenancy.py::test_files_are_kept_per_user` | Proved |
| TEN-5 Background work as the event's user | `backend/observability/inngest_mw.py` | `test_tenancy.py::test_background_work_is_the_events_user` | Proved |
| TEN-6 Cross-user counts, never rows | SQL functions `jap_last_submit`, `jap_applied_today` | `test_pacing.py::test_the_service_wide_counts_do_not_leak_other_peoples_rows` | Proved |
| TEN-7 Security codes by recipient address | `backend/pipeline/apply/security_code.py` | `test_code_routes.py::test_each_account_gets_its_own_address`, `test_code_routes.py::test_inbound_mail_gives_the_code_to_the_right_account`, `test_code_routes.py::test_inbound_mail_for_a_stranger_is_refused` | Proved |
| TEN-9 Security codes through a code domain | `backend/api/inbound.py`, `backend/pipeline/apply/security_code.py`, `infra/cloudflare/code-mail-worker.js`, migration `0029_forward_confirm` | `test_code_routes.py::test_on_a_code_domain_every_address_is_on_it`, `test_code_routes.py::test_a_code_domain_without_the_secret_is_not_offered`, `test_code_routes.py::test_a_raw_message_from_the_worker_gives_the_code_to_the_right_account`, `test_code_routes.py::test_gmails_forwarding_confirmation_is_shown_to_that_account_only`, `test_code_routes.py::test_only_googles_own_link_is_ever_taken_from_a_confirmation` | Proved |
| TEN-8 The admin never sees user content | `backend/api/admin.py` | none | Gap: no test checks that the admin screens leave out what users wrote |

## Agreements

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| CONSENT-1 Terms at sign-up, asked again | `backend/auth/consent.py` | `test_consent.py::test_sign_up_needs_the_tick_and_the_notice_it_showed`, `test_consent.py::test_a_notice_nobody_agreed_to_asks_before_anything_else`, `test_consent.py::test_a_newer_notice_asks_an_agreed_account_again` | Proved |
| CONSENT-2 Opt-in before applying | `backend/auth/consent.py`, `backend/pipeline/apply/flow.py` | `test_consent.py::test_nothing_is_prepared_without_the_opt_in`, `test_consent.py::test_taking_the_opt_in_back_stops_an_attempt_that_is_waiting` | Proved |
| CONSENT-3 Automatic mode needs its own agreement | `backend/auth/consent.py` | `test_consent.py::test_automatic_mode_needs_its_own_agreement`, `test_consent.py::test_taking_back_the_wider_opt_in_takes_the_narrower_one_with_it`, `test_consent.py::test_a_run_in_automatic_mode_picks_nothing_without_the_second_opt_in` | Proved |

## A person's data back or gone

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| DATA-1 Download my data | `backend/api/account.py` | `test_account_delete.py::test_export_holds_everything_of_mine_and_nothing_of_yours`, `test_account_delete.py::test_every_private_table_is_exported_and_deleted`, `test_code_routes.py::test_the_code_is_left_out_of_an_export` | Proved |
| DATA-2 Delete my account | `backend/pipeline/erasure.py` | `test_account_delete.py::test_delete_takes_everything_of_mine_and_nothing_of_yours`, `test_account_delete.py::test_delete_asks_for_the_password_and_the_address`, `test_account_delete.py::test_export_and_delete_work_without_agreeing_to_a_new_notice`, `test_billing.py::test_deleting_an_account_stops_the_money_first` | Proved |
| DATA-3 Retention | `backend/pipeline/retention.py` | `test_retention.py::test_old_traces_go_and_recent_ones_and_documents_stay`, `test_retention.py::test_every_users_folder_is_swept_not_only_the_first`, `test_observability.py::test_cleanup_keeps_30_days` | Proved |
| DATA-4 Every notice claim is a test | `frontend/src/pages/LegalPage.tsx`, `frontend/src/legal.ts` | `test_privacy_claims.py::test_every_claim_is_still_in_the_notice`, `test_privacy_claims.py::test_razorpay_is_sent_an_account_id_and_nothing_else`, `test_privacy_claims.py::test_untestable_claims_are_listed_with_a_reason` | Proved |

## Models and logs

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| PRIV-1 No personal data to a model | `backend/llm/redact.py`, `backend/llm/call.py` | `test_redact.py::test_every_spelling_is_redacted_and_guarded`, `test_llm_call.py::test_guard_blocks_and_nothing_is_sent`, `test_enrich.py::test_direct_fields_are_not_sent_for_extraction` | Proved |
| PRIV-2 One file talks to any AI provider | `backend/llm/client.py` | `test_isolation.py::test_only_the_client_talks_to_openrouter`, `test_llm_call.py::test_call_redacts_logs_and_validates`, `test_llm_call.py::test_every_call_caps_max_tokens` | Proved |
| PRIV-4 The guard is on the record | `backend/llm/redact.py`, `backend/llm/client.py`, `backend/llm/call.py` | `test_llm_call.py::test_an_adapter_takes_only_a_guarded_request`, `test_llm_call.py::test_every_llm_call_row_records_the_guard`, `test_ai_rules.py::test_health_counts_the_guard_per_provider_for_the_last_seven_days` | Proved |
| PRIV-3 Logs scrubbed | `backend/observability/scrub.py` | `test_observability.py::test_scrub_removes_secret_shapes_and_keeps_ids`, `test_observability.py::test_scrub_value_drops_personal_fields`, `test_observability.py::test_sentry_events_are_scrubbed` | Proved |

## Jobs

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| JOBS-1 Follow a board; fetch only job sites | `backend/sources/` | `test_sources.py::test_detect_url_checks_the_board`, `test_sources.py::test_detect_name_tries_each_ats`, `test_hosting.py::test_a_redirect_off_the_ats_is_refused`, `test_hosting.py::test_a_board_cannot_send_jap_anywhere_else` | Proved |
| JOBS-2 One row per job | `backend/pipeline/dedup.py`, `backend/pipeline/canonical.py` | `test_dedup_qa.py::test_dedup_qa_set`, `test_dedup.py::test_requisition_id_joins_different_titles`, `test_dedup.py::test_merge_and_split_are_remembered` | Proved |
| JOBS-3 Matching; skills never hide | `backend/pipeline/matching.py` | `test_matching.py::test_title_or_location_lists_newest_first`, `test_matching.py::test_skills_never_hide_a_job`, `test_matching.py::test_rule_change_refilters_without_a_fetch` | Proved |
| JOBS-4 Unfollow deletes nothing | `backend/pipeline/unfollow.py` | `test_unfollow.py::test_unfollow_closes_postings_and_jobs_and_deletes_nothing`, `test_unfollow.py::test_follow_again_reopens_and_updates_the_same_rows` | Proved |
| JOBS-5 A description read once, only when wanted | `backend/functions/enrich_posting.py` | `test_tenancy.py::test_a_job_nobody_wants_is_not_read`, `test_enrich.py::test_extract_fills_fields_once` | Proved |
| JOBS-6 Daily search in each account's zone | `backend/functions/triggers.py` | `test_triggers.py::test_the_daily_search_goes_by_each_accounts_own_zone` | Proved |
| JOBS-7 One search per account, side by side | `backend/functions/run_pipeline.py` | `test_triggers.py::test_a_queued_run_waits_for_that_users_own`, `test_triggers.py::test_another_users_search_does_not_hold_mine_up` | Proved |
| JOBS-8 A fresh board is reused | `backend/pipeline/ingest.py` | `test_ingest.py::test_a_board_someone_just_fetched_is_not_fetched_again`, `test_ingest.py::test_a_first_fetch_and_a_failed_one_are_never_fresh` | Proved |
| JOBS-9 Workable, SmartRecruiters and Recruitee for everyone | `backend/sources/workable.py`, `backend/sources/smartrecruiters.py`, `backend/sources/recruitee.py`, `backend/sources/detect.py`, `0028_more_ats` | `test_sources.py::test_workable_maps_direct_fields`, `test_sources.py::test_smartrecruiters_reads_each_posting_for_its_description`, `test_sources.py::test_smartrecruiters_empty_answer_is_no_board`, `test_sources.py::test_recruitee_maps_direct_fields_and_salary`, `test_sources.py::test_detect_name_finds_the_new_job_sites`, `test_hosting.py::test_a_board_cannot_send_jap_anywhere_else` | Proved |
| JOBS-10 Add a company by name | `backend/sources/detect.py`, `backend/pipeline/directory.py`, `backend/api/boards.py`, `backend/functions/fetch_board.py`, `0030_company_directory`, `frontend/src/pages/PreferencesPage.tsx` | `test_directory.py::test_a_name_is_tried_with_and_without_its_common_endings`, `test_directory.py::test_a_name_on_two_job_sites_returns_both_biggest_first`, `test_directory.py::test_lookup_returns_every_board_and_saves_nothing`, `test_directory.py::test_suggestions_come_from_the_shared_list_and_my_own_boards`, `test_directory.py::test_typing_never_calls_a_job_site`, `test_directory.py::test_a_picked_suggestion_is_checked_live_before_it_is_followed`, `test_directory.py::test_a_board_two_accounts_follow_is_suggested_to_everyone`, `test_directory.py::test_the_starter_list_job_adds_listed_boards_nobody_follows` | Proved |

## Applying

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| APPLY-1 Review mode | `backend/pipeline/apply/` | `test_apply.py::test_apply_now_stops_at_ready_for_review`, `test_apply.py::test_facts_only_i_know_go_to_needs_input_and_the_answer_bank`, `test_apply.py::test_captcha_and_missing_files_block` | Proved |
| APPLY-2 Submit at most once | `backend/pipeline/apply/flow.py`, trigger on `application` | `test_apply.py::test_submit_never_presses_twice`, `test_apply.py::test_unconfirmed_submit_fails_and_unpressed_submit_retries`, `test_schema.py::test_one_applied_per_listing_and_applied_is_frozen` | Proved |
| APPLY-3 Sending off never submits | `backend/pipeline/apply/flow.py` | `test_apply.py::test_sending_off_never_opens_the_form` | Proved |
| APPLY-4 Automatic mode and the skills bar | `backend/pipeline/apply/flow.py` | `test_apply.py::test_automatic_mode_picks_only_at_or_above_the_skills_bar`, `test_hardening.py::test_automatic_mode_applies_unless_unclear` | Proved |
| APPLY-5 Cover letter only when required | `backend/pipeline/cover_letter.py` | `test_cover_letter.py::test_mandatory_letter_is_written_checked_and_signed_locally`, `test_cover_letter.py::test_optional_letter_and_no_field_get_no_letter`, `test_cover_letter.py::test_an_untrue_claim_regenerates_once` | Proved |
| APPLY-6 Pacing | `backend/pipeline/apply/flow.py` | `test_apply.py::test_cap_and_gap`, `test_pacing.py::test_a_gap_is_kept_between_two_applications_to_one_site`, `test_pacing.py::test_the_service_stops_at_its_own_daily_ceiling`, `test_pacing.py::test_a_paused_account_sends_nothing` | Proved |
| APPLY-7 One browser per account | `backend/functions/apply_listing.py` | `test_pacing.py::test_applying_is_one_browser_per_user_under_a_service_ceiling` | Proved |
| APPLY-8 Automatic only where the admin allows | `backend/pipeline/limits.py`, `backend/pipeline/apply/flow.py`, `backend/api/admin.py` | `test_launch_switches.py::test_automatic_mode_is_the_admins_to_allow_account_by_account`, `test_apply.py::test_automatic_mode_without_the_admins_say_so_prepares_in_review` | Proved |

## Limits, AI budgets and paying

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| BILL-1 `limits_for` decides | `backend/pipeline/limits.py` | `test_billing.py::test_the_admins_numbers_for_one_account_beat_the_plan`, `test_billing.py::test_a_user_can_still_hold_themselves_below_their_plan`, `test_billing.py::test_a_plan_that_no_longer_exists_falls_back_to_free`, `test_tenancy.py::test_the_free_plan_caps_companies_followed` | Proved |
| BILL-2 Three AI budgets | `backend/llm/spend.py` | `test_tenancy.py::test_one_user_at_their_limit_stops_only_them`, `test_tenancy.py::test_the_service_budget_and_the_total_limit`, `test_llm_call.py::test_spend_cap_stops_calls` | Proved |
| BILL-3 Your own key, checked first | `backend/llm/secrets.py`, `backend/llm/client.py`, `backend/api/profile.py` | `test_byok.py::test_a_sealed_key_opens_only_for_its_owner`, `test_byok.py::test_the_hint_is_only_the_last_four`, `test_byok.py::test_my_own_key_is_used_and_billed_to_me_not_to_jap`, `test_own_models.py::test_openrouter_says_whether_a_key_is_good`, `test_own_models.py::test_a_wrong_key_is_refused_and_not_saved`, `test_own_models.py::test_nothing_is_saved_when_openrouter_cannot_be_reached` | Proved; never run against OpenRouter itself |
| BILL-8 Any provider | `backend/llm/providers.py`, `backend/llm/client.py`, `backend/api/own_ai.py` | `test_any_provider.py::test_only_offered_providers_are_listed_and_saved`, `test_any_provider.py::test_a_wrong_key_for_any_provider_is_refused_and_not_saved`, `test_any_provider.py::test_a_key_for_another_provider_replaces_the_old_one`, `test_any_provider.py::test_a_deepseek_key_is_used_for_my_work_and_billed_to_me`, `test_any_provider.py::test_every_provider_gets_only_redacted_text`, `test_any_provider.py::test_json_mode_reply_is_validated_and_retried_once`, `test_any_provider.py::test_a_custom_address_on_a_private_network_is_refused`, `test_any_provider.py::test_a_provider_turned_off_stops_my_ai_with_the_reason`, `test_any_provider.py::test_the_test_button_says_whether_my_model_answers`, `test_any_provider.py::test_an_anthropic_key_is_sent_to_the_messages_api_in_its_own_shape`, `test_any_provider.py::test_anthropics_schema_drops_what_it_cannot_take_and_closes_every_object`, `test_any_provider.py::test_an_anthropic_reply_cut_short_or_declined_is_an_error_not_an_answer`, `test_any_provider.py::test_an_anthropic_key_refused_or_out_of_credit_stops_with_the_reason`, `test_any_provider.py::test_an_anthropic_key_is_checked_and_its_models_listed_by_name` | Proved; never run against a real provider |
| BILL-9 Admin allows or blocks providers and models | `backend/llm/rules.py`, `backend/api/admin.py`, `backend/api/own_ai.py`, `backend/llm/call.py` | `test_ai_rules.py::test_a_blocked_provider_is_shown_greyed_with_the_reason_and_cannot_be_saved`, `test_ai_rules.py::test_a_block_for_everyone_stops_an_account_already_on_it_with_the_reason`, `test_ai_rules.py::test_one_account_can_be_allowed_a_provider_the_rest_do_not_have`, `test_ai_rules.py::test_a_blocked_model_cannot_be_picked_and_stops_work_already_on_it`, `test_ai_rules.py::test_only_the_admin_sets_rules_and_removing_one_lets_the_ai_run_again` | Proved; the Settings card not looked at in a browser |
| BILL-7 Your own models | `backend/llm/call.py`, `backend/llm/client.py`, `backend/api/profile.py` | `test_own_models.py::test_only_models_that_return_json_are_listed`, `test_own_models.py::test_the_model_list_comes_from_my_provider`, `test_own_models.py::test_a_model_not_in_the_list_is_refused`, `test_own_models.py::test_my_writing_model_is_used_for_my_cover_letter`, `test_own_models.py::test_with_no_choice_the_server_models_are_used`, `test_own_models.py::test_my_models_never_run_without_my_key` | Proved; never run against OpenRouter itself |
| BILL-4 Signed webhook, once, never backwards | `backend/api/webhooks.py`, `backend/billing/service.py` | `test_billing.py::test_an_unsigned_webhook_is_not_found_and_changes_nothing`, `test_billing.py::test_the_same_delivery_twice_is_handled_once`, `test_billing.py::test_a_webhook_that_arrives_late_does_not_undo_a_newer_one`, `test_billing.py::test_the_webhook_is_off_when_no_provider_is_configured` | Proved; never run against Razorpay |
| BILL-5 Checkout and grace | `backend/api/billing.py` | `test_billing.py::test_checkout_sends_the_browser_to_the_providers_page`, `test_billing.py::test_checkout_is_refused_while_the_service_is_not_selling`, `test_billing.py::test_a_failed_renewal_keeps_the_plan_to_the_end_of_the_period` | Proved |
| BILL-6 No AI on JAP's key without a grant | `backend/pipeline/limits.py`, `backend/llm/call.py` | `test_launch_switches.py::test_a_new_account_gets_no_ai_on_japs_key_until_the_admin_grants_it`, `test_launch_switches.py::test_an_accounts_own_key_works_with_no_grant`, `test_launch_switches.py::test_no_plan_includes_ai_on_japs_key` | Proved |

## Running it

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| OPS-1 `/api/inngest` only on the worker | `backend/main.py` | `test_hosting.py::test_the_api_process_does_not_mount_the_inngest_endpoint`, `test_auth.py::test_inngest_endpoint_refuses_proxied_requests` | Proved |
| OPS-2 Health and alerts | `backend/observability/` | `test_health.py::test_health_all_ok`, `test_health.py::test_health_reports_ollama_down`, `test_observability.py::test_health_alerts_are_sent_once` | Proved |
| OPS-3 Daily dumps, encrypted | `backend/pipeline/backup.py` | `test_hardening.py::test_backup_files`, `test_hardening.py::test_backup_encrypted_to_a_key_the_server_does_not_hold`, `test_hardening.py::test_backup_refuses_plaintext_when_age_is_missing`, `test_hardening.py::test_make_backup_writes_the_daily_backups_file_from_inside_the_app_container` | Proved; Gap: no restore drill has been done |
| OPS-4 Release by tag | `.github/workflows/release.yml`, `infra/scripts/deploy.sh` | none | Gap: no `v*` tag has ever been pushed |
| OPS-5 Version from git tags | not built | none | Gap: not built; the version is still edited in four files by hand (`AGENTS.md`, Releases) |

## The site in a browser

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| UI-2 First-time setup walkthrough | `backend/pipeline/setup.py`, `backend/api/setup.py`, `0027_setup`, `frontend/src/components/Setup.tsx`, `backend/pipeline/feedback.py` | `test_setup.py::test_a_new_account_sees_setup_and_each_step_ticks_from_its_own_data`, `test_setup.py::test_each_account_sees_only_its_own_setup_steps`, `test_setup.py::test_setup_is_done_only_when_every_step_is_and_then_never_shows_again`, `test_setup.py::test_skipping_puts_setup_away_for_good_at_any_step`, `test_setup.py::test_the_admin_never_sees_setup`, `test_setup.py::test_setup_needs_a_signed_in_account`, `test_setup.py::test_first_company_waits_while_setup_shows_and_finishing_asks_about_setup_instead`, `test_setup.py::test_skipping_setup_gives_first_company_back` | Proved for the steps, the outcome and the questions; the card, the step bar and the highlighted section are browser code with no UI test runner, looked at by hand on a dev stack at desktop and phone width; the migration marking accounts that had already started is not covered by a test |
| UI-3 Profile link icons | `frontend/src/pages/linkBrands.ts`, `frontend/src/pages/LinkIcon.tsx`, `frontend/src/pages/ProfilePage.tsx`, `backend/pipeline/apply/fields.py` | `test_profile_links.py::test_a_website_field_gets_the_link_named_for_what_it_asks`, `test_profile_links.py::test_a_website_field_takes_my_own_site_over_a_profile_elsewhere`, `test_profile_links.py::test_every_known_site_has_hosts_a_colour_and_a_logo`, `test_profile_links.py::test_a_link_row_shows_its_icon_and_names_a_known_site_by_its_address` | Proved for the site list, the row's markup and the website field; the tiles were looked at in a browser in light, dark and phone width on a page that renders the rows with the real stylesheet, not on a full stack with a signed-in account |
| UI-4 Light, Dark or System | `frontend/src/theme.ts`, `frontend/public/theme-boot.js`, `frontend/index.html`, `frontend/src/main.tsx`, `frontend/src/pages/SettingsPage.tsx`, `frontend/src/styles.css` | `test_theme.py::test_the_saved_theme_is_applied_by_a_script_file_before_the_page_draws`, `test_theme.py::test_the_boot_script_and_the_app_read_the_same_key_and_values`, `test_theme.py::test_dark_chosen_and_dark_from_the_device_use_the_same_colours_for_every_token`, `test_theme.py::test_every_colour_token_the_stylesheet_uses_is_defined`, `test_theme.py::test_settings_offers_light_dark_and_system_on_this_device` | Proved for the files the browser runs; picking each option, the choice surviving a reload and a second tab following it were checked in a headless browser against the dev server with the API mocked, not on a full stack or a phone |
| UI-1 Tab title, icon and link preview | `frontend/index.html`, `frontend/public/`, `frontend/src/App.tsx` | `test_brand.py::test_the_tab_says_jap_and_shows_its_icon`, `test_brand.py::test_a_shared_link_shows_the_name_a_line_and_a_picture`, `test_brand.py::test_each_screen_puts_its_name_and_the_waiting_count_in_the_tab` | Proved; the tab and a link preview not yet looked at on live |

## What testers tell the admin

| Requirement | Code | Tests | State |
| --- | --- | --- | --- |
| FB-1 Feedback button | `frontend/src/components/Feedback.tsx`, `backend/api/feedback.py` | `test_feedback.py::test_the_button_keeps_what_i_wrote_with_the_screen_version_and_trace`, `test_feedback.py::test_an_empty_or_unknown_entry_is_refused` | Proved; the button and its box looked at in a browser on a dev stack, not on live |
| FB-2 Pop-ups at good moments | `backend/pipeline/feedback.py` (due), `frontend/src/components/Feedback.tsx` (calm) | `test_feedback.py::test_a_moment_is_asked_once_after_a_fresh_first_step_and_not_again`, `test_setup.py::test_first_company_waits_while_setup_shows_and_finishing_asks_about_setup_instead`, `test_feedback.py::test_moments_come_in_order_at_most_one_a_day`, `test_feedback.py::test_an_old_first_step_is_not_asked_about`, `test_feedback.py::test_the_admin_is_never_asked` | Proved for when a question is due; waiting for a calm screen is browser code with no UI test runner, seen working by hand on a dev stack |
| FB-3 Check-in | `backend/pipeline/feedback.py` | `test_feedback.py::test_the_check_in_comes_at_a_week_then_weekly_then_monthly` | Proved |
| FB-4 Admin Feedback page, trace kept safe | `backend/api/feedback.py`, `backend/pipeline/feedback.py`, `frontend/src/trace.ts`, `frontend/src/pages/FeedbackPage.tsx`, `0026_feedback` | `test_feedback.py::test_the_admin_reads_every_entry_with_its_context_and_marks_it_done`, `test_feedback.py::test_only_the_admin_reads_feedback_and_each_account_writes_only_its_own`, `test_feedback.py::test_what_a_tester_writes_is_never_logged`, `test_privacy_claims.py::test_feedback_is_what_the_admin_reads_and_nothing_else_comes_with_it`, `test_account_delete.py::test_export_holds_everything_of_mine_and_nothing_of_yours`, `test_tenancy.py::test_every_private_table_has_a_user_and_a_policy` | Proved |
