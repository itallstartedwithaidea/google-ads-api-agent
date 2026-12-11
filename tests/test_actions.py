"""Every Google Ads action must build valid queries and requests."""

import pytest
from fake_google_ads import load_action, unknown_fields

M, S = "main-agent/", "sub-agents/"
C = {"customer_id": "123-456-7890"}
CASES = [
    (M + "01_label_manager.py", [
        dict(action="list_labels"), dict(action="create_label", name="x", color="#FF0000"),
        dict(action="apply_label", label_id="1", campaign_ids=["2"], entity_type="CAMPAIGN", entity_ids=["2"]),
        dict(action="remove_label", label_id="1", campaign_ids=["2"], entity_type="CAMPAIGN", entity_ids=["2"]),
        dict(action="list_labeled_entities", label_id="1", entity_type="CAMPAIGN"),
    ]),
    (M + "02_conversion_tracking_manager.py", [
        dict(action="list_conversion_actions"), dict(action="get_conversion_attribution"),
        dict(action="create_conversion_action", name="Lead", category="SUBMIT_LEAD_FORM"),
        dict(action="update_conversion_action", conversion_action_id="1", name="Lead 2"),
    ]),
    (M + "03_audience_manager.py", [
        dict(action="list_audiences"), dict(action="get_audience_performance", date_range="LAST_90_DAYS"),
        dict(action="add_audience_to_campaign", campaign_id="1", user_list_id="2"),
        dict(action="add_audience_to_ad_group", ad_group_id="1", user_list_id="2"),
    ]),
    (M + "04_asset_manager.py", [
        dict(action="list"), dict(action="create_sitelink", asset_data={"link_text": "a", "final_urls": ["https://example.com"]}),
        dict(action="create_callout", asset_data={"callout_text": "a", "text": "a"}),
        dict(action="create_call", asset_data={"phone_number": "5555550100", "country_code": "US"}),
        dict(action="link_to_campaign", campaign_id="1", asset_id="2", field_type="SITELINK", asset_resource_name="customers/1/assets/2"),
        dict(action="link_to_ad_group", ad_group_id="1", asset_id="2", field_type="SITELINK", asset_resource_name="customers/1/assets/2"),
    ]),
    (M + "05_budget_manager.py", [
        dict(action="list_budgets"), dict(action="create_budget", name="b", amount=10),
        dict(action="update_budget", budget_id="1", amount=10), dict(action="get_pacing"),
    ]),
    (M + "06_rsa_ad_manager.py", [
        dict(action="list", include_metrics=True, date_range="LAST_90_DAYS"), dict(action="list"),
        dict(action="pause", ad_group_id="1", ad_id="2"),
        dict(action="create", ad_group_id="1", final_url="https://example.com", final_urls=["https://example.com"],
             ad_data={"final_urls": ["https://example.com"], "headlines": ["a", "b", "c"], "descriptions": ["d", "e"]}),
    ]),
    (M + "07_bid_keyword_manager.py", [
        dict(action="get_keyword_bids", date_range="LAST_90_DAYS"), dict(action="get_bid_modifiers", campaign_id="1"),
        dict(action="update_keyword_bid", ad_group_id="1", criterion_id="2", cpc_bid=1.5, keyword_id="2"),
        dict(action="update_ad_group_bid", ad_group_id="1", cpc_bid=1.5),
        dict(action="add_keywords", ad_group_id="1", keywords=[{"keyword": "a", "match_type": "EXACT"}]),
        dict(action="add_keywords_from_search_terms", ad_group_id="1", campaign_id="1"),
    ]),
    (M + "08_negative_keywords_manager.py", [
        dict(action="list_campaign_negatives", campaign_id="1"), dict(action="list_shared_sets"),
        dict(action="add_campaign_negative", campaign_id="1", keyword_text="free"),
        dict(action="create_shared_set", keyword_text="list"), dict(action="add_to_shared_set", shared_set_id="1", keyword_text="free"),
        dict(action="remove_negative", resource_name="customers/1/campaignCriteria/1~2"),
    ]),
    (M + "09_campaign_adgroup_manager.py", [
        dict(action="list_campaigns", date_range="LAST_90_DAYS"), dict(action="find_campaign", campaign_name="a"),
        dict(action="get_campaign", campaign_id="1"), dict(action="list_ad_groups", campaign_id="1"),
        dict(action="update_status", campaign_id="1", data={"status": "PAUSED"}),
        dict(action="create_ad_group", campaign_id="1", ad_group_name="a", default_cpc=1),
        dict(action="update_ad_group_status", ad_group_id="1", data={"status": "PAUSED"}),
        dict(action="update_ad_group_bid", ad_group_id="1", default_cpc=1),
    ]),
    (M + "11_account_access_checker.py", [dict(operation="list_accessible"), dict(operation="get_hierarchy", customer_id="1234567890"), dict(operation="search", search="a")]),
    (M + "12_scripts_manager.py", [dict(action="list_scripts")]),
    (M + "13_experiments_manager.py", [
        dict(action="list_experiments"), dict(action="get_experiment_results", experiment_id="1"),
        dict(action="create_experiment", name="e", base_campaign_id="1", campaign_id="1", start_date="2030-01-01", end_date="2030-02-01"),
        dict(action="end_experiment", experiment_id="1"), dict(action="promote_experiment", experiment_id="1"),
    ]),
    (M + "15_check_user_access.py", [dict()]),
    (M + "19_query_planner.py", [
        dict(action="get_account_summary", date_range="LAST_90_DAYS"), dict(action="build_query_plan", intent="top campaigns"),
        dict(action="estimate_row_count"), dict(action="validate_completeness", detail_cost_total=1, detail_row_count=1),
    ]),
    (M + "20_recommendations_manager.py", [
        dict(action="list_recommendations"), dict(action="get_recommendation_impact"),
        dict(action="apply_recommendation", resource_name="customers/1/recommendations/2"),
        dict(action="dismiss_recommendation", resource_name="customers/1/recommendations/2"),
    ]),
    (M + "21_search_term_manager.py", [dict(action="get_wasted_spend", date_range="LAST_90_DAYS"), dict(action="get_converting_terms"), dict(action="list_search_terms")]),
    (M + "22_geo_location_manager.py", [
        dict(action="list_geo_performance", date_range="LAST_90_DAYS"), dict(action="list_targeted_locations", campaign_id="1"),
        dict(action="list_excluded_locations", campaign_id="1"), dict(action="search_geo_targets", geo_query="Phoenix"),
        dict(action="add_location_targets", campaign_id="1", geo_target_ids=["1"]),
        dict(action="exclude_locations", campaign_id="1", geo_target_ids=["1"]),
        dict(action="remove_location_target", campaign_id="1", criterion_id="1"),
        dict(action="update_location_bid_modifier", campaign_id="1", criterion_id="1", bid_modifier=1.1),
    ]),
    (M + "23_device_performance_manager.py", [
        dict(action="list_device_performance", date_range="LAST_90_DAYS"), dict(action="get_device_recommendations"),
        dict(action="update_device_bid_modifier", campaign_id="1", device="MOBILE", bid_modifier=0.8),
    ]),
    (M + "24_change_history_manager.py", [dict(action=a) for a in ("list_changes", "list_budget_changes", "list_bid_changes", "list_status_changes")]),
    (M + "25_campaign_creator.py", [
        *(dict(action="create_search_campaign", name="c", daily_budget=10, bidding_strategy=b, target_cpa=5, target_roas=2,
               start_date="2030-01-01", end_date="2030-02-01", geo_targets=["1014221", "Phoenix"], final_url="https://example.com")
          for b in ("MAXIMIZE_CONVERSIONS", "TARGET_CPA", "TARGET_ROAS", "MAXIMIZE_CLICKS", "MANUAL_CPC")),
        dict(action="create_display_campaign", name="c", daily_budget=10), dict(action="create_pmax_campaign", name="c", daily_budget=10, final_url="https://example.com"),
    ]),
    (M + "26_ad_schedule_manager.py", [
        dict(action="get_ad_schedule", campaign_id="1"), dict(action="get_hourly_performance", date_range="LAST_90_DAYS"),
        dict(action="set_ad_schedule", campaign_id="1", day_of_week="MONDAY", start_hour=8, end_hour=17, bid_modifier=1.1),
        dict(action="remove_ad_schedule", criterion_resource_name="customers/1/campaignCriteria/1~2"),
    ]),
    (M + "27_bidding_strategy_manager.py", [
        dict(action="list_bidding_strategies", date_range="LAST_90_DAYS"), dict(action="list_bidding_strategies", portfolio_only=True),
        dict(action="set_target_cpa", campaign_id="1", target_cpa=5), dict(action="set_target_roas", campaign_id="1", target_roas=2),
        dict(action="create_portfolio_strategy", name="p", strategy_type="TARGET_CPA", target_cpa=5),
        dict(action="add_to_portfolio", campaign_id="1", portfolio_strategy_id="2"),
        *(dict(action="switch_bidding_strategy", campaign_id="1", new_strategy=b, target_cpa=5, target_roas=2, max_cpc_limit=3)
          for b in ("MAXIMIZE_CONVERSIONS", "MAXIMIZE_CONVERSION_VALUE", "TARGET_CPA", "TARGET_ROAS", "MAXIMIZE_CLICKS", "MANUAL_CPC")),
    ]),
    (M + "28_pmax_asset_group_manager.py", [
        dict(action="list_asset_groups", date_range="LAST_90_DAYS"), dict(action="get_asset_performance", campaign_id="1"),
        dict(action="create_asset_group", campaign_id="1", name="a", final_url="https://example.com"),
        dict(action="add_assets", asset_group_id="1", asset_type="HEADLINE", texts=["a"]),
    ]),
    (S + "creative/01_responsive_display_ads_manager.py", [
        dict(action="list", date_range="LAST_90_DAYS"), dict(action="pause", ad_group_id="1", ad_id="2"), dict(action="enable", ad_group_id="1", ad_id="2"),
    ]),
    (S + "creative/02_demand_gen_ads_manager.py", [
        dict(action="list_campaigns", date_range="LAST_90_DAYS"), dict(action="list_ads"), dict(action="pause_ad", ad_group_id="1", ad_id="2"),
        dict(action="pause_campaign", campaign_id="1"),
        dict(action="create_campaign", campaign_data={"name": "c", "daily_budget": 10, "budget": 10}),
    ]),
    (S + "reporting/01_performance_reporter.py", [
        dict(report_type=t, date_range="LAST_90_DAYS") for t in ("account", "campaign", "ad_group", "keyword", "ad", "device", "geo", "hour_of_day", "day_of_week", "search_term")
    ]),
    (S + "reporting/02_search_terms_analyzer.py", [dict(date_range="LAST_90_DAYS", min_cost=0, min_clicks=0, min_conversions=0)]),
    (S + "reporting/03_interactive_keyword_viewer.py", [dict(action=a) for a in ("view_keywords", "filter_low_qs", "filter_no_conversions", "get_quality_analysis")]),
    (S + "reporting/04_interactive_ad_viewer.py", [dict(action="view_ads", date_range="LAST_90_DAYS"), dict(action="view_ad_detail", ad_id="1", ad_group_id="1")]),
    (S + "reporting/05_auction_insights_reporter.py", [dict(date_range="LAST_90_DAYS", campaign_ids=["1"])]),
    (S + "reporting/06_change_history_auditor.py", [dict(), dict(detailed=True, date_range="LAST_90_DAYS", resource_type="CAMPAIGN")]),
    (S + "reporting/07_pmax_enhanced_reporting.py", [
        dict(action=a, campaign_id="1", asset_group_id="1", date_range="LAST_90_DAYS")
        for a in ("get_full_report", "get_asset_combinations", "get_asset_performance", "get_placements", "get_search_terms", "view_asset_group_previews")
    ]),
    (S + "research/01_keyword_planner.py", [dict(action="generate_ideas", keywords=["a"], url="https://example.com"), dict(action="get_historical_metrics", keywords=["a"])]),
]
PARAMS = [pytest.param(f, kw, id=f"{f.split('/')[-1][:-3]}-{i}") for f, cases in CASES for i, kw in enumerate(cases)]
# Results that mean "nothing found", which is right for an empty account.
EMPTY = ("not found", "no account", "no data", "no ads", "no keywords", "no campaign")


@pytest.mark.parametrize("path, kwargs", PARAMS)
def test_action(path, kwargs, monkeypatch):
    import inspect

    from google.ads.googleads.client import GoogleAdsClient

    module, calls = load_action(path, monkeypatch)
    accepted = inspect.signature(module.run).parameters
    full = {**C, **kwargs} if "customer_id" in accepted else kwargs
    result = module.run(**{k: v for k, v in full.items() if k in accepted})

    client = GoogleAdsClient.load_from_dict({
        "developer_token": "t", "client_id": "t", "client_secret": "t", "refresh_token": "t", "use_proto_plus": True,
    })
    for kind, value in calls:
        if kind == "query":
            assert not unknown_fields(value, client), value
    if isinstance(result, dict) and (result.get("status") == "error" or "error" in result):
        message = str(result).lower()
        assert any(e in message for e in EMPTY), result


def test_campaign_name_must_match_one_campaign(monkeypatch):
    from types import SimpleNamespace as NS

    find = load_action(M + "09_campaign_adgroup_manager.py", monkeypatch)[0].find_one_campaign

    def ads(*names):
        rows = [NS(campaign=NS(id=i, name=n)) for i, n in enumerate(names, 1)]
        return NS(search=lambda **_: rows)

    assert find(ads("Brand US"), "1", "brand") == (1, None)
    assert find(ads("Brand US", "Brand"), "1", "brand") == (2, None)
    assert find(ads(), "1", "brand")[0] is None
    assert "Brand UK (2)" in find(ads("Brand US", "Brand UK"), "1", "brand")[1]
