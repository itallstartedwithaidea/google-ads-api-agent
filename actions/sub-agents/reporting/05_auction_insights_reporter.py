try:
    from google.ads.googleads.client import GoogleAdsClient
    from google.ads.googleads.errors import GoogleAdsException
except ImportError:
    import subprocess
    subprocess.check_call(['pip', 'install', 'google-ads'])
    from google.ads.googleads.client import GoogleAdsClient
    from google.ads.googleads.errors import GoogleAdsException

def get_client(login_customer_id=None):
    credentials = {
        "developer_token": secrets["DEVELOPER_TOKEN"],
        "client_id": secrets["CLIENT_ID"],
        "client_secret": secrets["CLIENT_SECRET"],
        "refresh_token": secrets["REFRESH_TOKEN"],
        "use_proto_plus": True
    }
    if login_customer_id:
        credentials["login_customer_id"] = str(login_customer_id).replace("-", "")
    return GoogleAdsClient.load_from_dict(credentials)

def date_clause(date_range):
    """GAQL date filter. Google names only some ranges, so the rest become dates.

    Also takes "YYYY-MM-DD,YYYY-MM-DD".
    """
    from datetime import date, timedelta

    text = str(date_range or "LAST_30_DAYS").strip().upper()
    if text in ("TODAY", "YESTERDAY", "LAST_7_DAYS", "LAST_14_DAYS", "LAST_30_DAYS", "LAST_BUSINESS_WEEK",
                "THIS_MONTH", "LAST_MONTH", "THIS_WEEK_SUN_TODAY", "THIS_WEEK_MON_TODAY",
                "LAST_WEEK_SUN_SAT", "LAST_WEEK_MON_SUN"):
        return f"segments.date DURING {text}"

    today, day = date.today(), timedelta(days=1)
    quarter = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
    parts = text.split("_")
    if "," in text:
        start, end = (date.fromisoformat(part.strip()) for part in text.split(","))
    elif len(parts) == 3 and parts[0] == "LAST" and parts[1].isdigit() and parts[2] == "DAYS":
        start, end = today - int(parts[1]) * day, today - day
    elif text == "THIS_QUARTER":
        start, end = quarter, today
    elif text == "LAST_QUARTER":
        end = quarter - day
        start = date(end.year, end.month - 2, 1)
    elif text == "THIS_YEAR":
        start, end = date(today.year, 1, 1), today
    elif text == "LAST_YEAR":
        start, end = date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)
    else:
        raise ValueError(f"Unknown date range '{date_range}'. Use a name such as LAST_30_DAYS or 'YYYY-MM-DD,YYYY-MM-DD'.")
    return f"segments.date BETWEEN '{start}' AND '{end}'"

INSIGHT_METRICS = {
    "impression_share": "auction_insight_search_impression_share",
    "overlap_rate": "auction_insight_search_overlap_rate",
    "position_above_rate": "auction_insight_search_position_above_rate",
    "top_of_page_rate": "auction_insight_search_top_impression_percentage",
    "outranking_share": "auction_insight_search_outranking_share",
}

def get_auction_insights_by_campaign(client, customer_id, date_range, campaign_ids=None):
    """One row per campaign and competitor domain.

    Google returns these metrics only to developer tokens it has approved for them.
    """
    ga_service = client.get_service("GoogleAdsService")
    where = f"campaign.advertising_channel_type = 'SEARCH' AND {date_clause(date_range)}"
    if campaign_ids:
        where += f" AND campaign.id IN ({', '.join(str(i) for i in campaign_ids)})"

    query = f"""
        SELECT campaign.id, campaign.name, segments.auction_insight_domain,
            {", ".join("metrics." + m for m in INSIGHT_METRICS.values())}
        FROM campaign WHERE {where}
        ORDER BY metrics.auction_insight_search_impression_share DESC LIMIT 1000
    """

    results = []
    for row in ga_service.search(customer_id=customer_id, query=query):
        results.append({
            "campaign_id": row.campaign.id, "campaign_name": row.campaign.name,
            "domain": row.segments.auction_insight_domain,
            **{name: round(getattr(row.metrics, metric) * 100, 1) for name, metric in INSIGHT_METRICS.items()}
        })
    return results

def get_your_performance(client, customer_id, date_range, campaign_ids=None):
    """Your own Search impression share, weighted by impressions."""
    ga_service = client.get_service("GoogleAdsService")
    where = f"campaign.advertising_channel_type = 'SEARCH' AND {date_clause(date_range)}"
    if campaign_ids:
        where += f" AND campaign.id IN ({', '.join(str(i) for i in campaign_ids)})"
    query = f"""
        SELECT campaign.id, metrics.impressions, metrics.search_impression_share
        FROM campaign WHERE {where}
    """
    shown = eligible = 0
    for row in ga_service.search(customer_id=customer_id, query=query):
        if row.metrics.search_impression_share:
            shown += row.metrics.impressions
            eligible += row.metrics.impressions / row.metrics.search_impression_share
    return {"impression_share": round(shown / eligible * 100, 1)} if eligible else None

def summarize_competitors(rows):
    """Each domain's highest figures across the campaigns, because Google gives no account-wide row."""
    best = {}
    for row in rows:
        entry = best.setdefault(row["domain"], {"domain": row["domain"], "campaigns": 0, **dict.fromkeys(INSIGHT_METRICS, 0)})
        entry["campaigns"] += 1
        for name in INSIGHT_METRICS:
            entry[name] = max(entry[name], row[name])
    return sorted(best.values(), key=lambda x: x["impression_share"], reverse=True)[:20]

def run(customer_id, date_range="LAST_30_DAYS", login_customer_id=None, campaign_ids=None):
    try:
        customer_id = str(customer_id).replace("-", "")
        if login_customer_id:
            login_customer_id = str(login_customer_id).replace("-", "")
        client = get_client(login_customer_id)

        rows = get_auction_insights_by_campaign(client, customer_id, date_range, campaign_ids)
        summary = {
            "your_performance": get_your_performance(client, customer_id, date_range, campaign_ids),
            "top_competitors": summarize_competitors(rows)
        }
        by_campaign = rows if campaign_ids else []

        analysis = []
        if summary["your_performance"] and summary["top_competitors"]:
            your_is = summary["your_performance"]["impression_share"]
            for comp in summary["top_competitors"][:10]:
                threat_level = "LOW"
                if comp["impression_share"] > your_is * 0.8:
                    threat_level = "HIGH"
                elif comp["impression_share"] > your_is * 0.5:
                    threat_level = "MEDIUM"
                analysis.append({"domain": comp["domain"], "their_impression_share": comp["impression_share"], "your_impression_share": your_is, "overlap_rate": comp["overlap_rate"], "they_beat_you_rate": comp["position_above_rate"], "threat_level": threat_level})

        return {"status": "success", "date_range": date_range, "your_performance": summary["your_performance"], "competitor_count": len(summary["top_competitors"]), "top_competitors": summary["top_competitors"][:10], "competitive_analysis": analysis, "by_campaign": by_campaign if by_campaign else None}

    except GoogleAdsException as ex:
        errors = [{"code": str(e.error_code), "message": e.message} for e in ex.failure.errors]
        return {"status": "error", "request_id": ex.request_id, "errors": errors}
    except Exception as e:
        return {"status": "error", "message": str(e)}
