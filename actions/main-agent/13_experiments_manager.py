import subprocess
subprocess.check_call(["pip", "install", "google-ads>=35.2.0"])

from google.ads.googleads.client import GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException
import json

MICROS = 1_000_000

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

def get_client():
    return GoogleAdsClient.load_from_dict({
        "developer_token": secrets["GOOGLE_ADS_DEVELOPER_TOKEN"],
        "client_id": secrets["GOOGLE_ADS_CLIENT_ID"],
        "client_secret": secrets["GOOGLE_ADS_CLIENT_SECRET"],
        "refresh_token": secrets["GOOGLE_ADS_REFRESH_TOKEN"],
        "login_customer_id": secrets.get("GOOGLE_ADS_LOGIN_CUSTOMER_ID", "").replace("-", ""),
        "use_proto_plus": True
    })

def resolve_customer_id(client, search=None, customer_id=None):
    if customer_id:
        return customer_id.replace("-", "")
    if not search:
        raise ValueError("Either customer_id or search parameter required")

    login_id = secrets.get("GOOGLE_ADS_LOGIN_CUSTOMER_ID", "").replace("-", "")
    ga_service = client.get_service("GoogleAdsService")

    query = "SELECT customer_client.id, customer_client.descriptive_name FROM customer_client WHERE customer_client.manager = FALSE"
    response = ga_service.search(customer_id=login_id, query=query)

    search_lower = search.lower()
    for row in response:
        if search_lower in row.customer_client.descriptive_name.lower():
            return str(row.customer_client.id)

    raise ValueError(f"No account found matching '{search}'")

def list_experiments(client, customer_id, status=None, campaign_ids=None, name_contains=None,
                     cost_min=None, cost_max=None, date_range="LAST_30_DAYS", limit=100):
    ga_service = client.get_service("GoogleAdsService")

    query = """
        SELECT
            experiment.resource_name,
            experiment.experiment_id,
            experiment.name,
            experiment.description,
            experiment.status,
            experiment.start_date,
            experiment.end_date,
            experiment.goals,
            experiment.long_running_operation
        FROM experiment
    """

    conditions = []
    if status:
        conditions.append(f"experiment.status = '{status}'")

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    try:
        response = ga_service.search(customer_id=customer_id, query=query)

        results = []
        for row in response:
            name = row.experiment.name

            if name_contains and name_contains.lower() not in name.lower():
                continue

            results.append({
                "experiment_id": str(row.experiment.experiment_id),
                "resource_name": row.experiment.resource_name,
                "name": name,
                "description": row.experiment.description,
                "status": str(row.experiment.status).replace("ExperimentStatusEnum.ExperimentStatus.", ""),
                "start_date": row.experiment.start_date,
                "end_date": row.experiment.end_date
            })

        return {
            "status": "success", 
            "experiments": results[:limit], 
            "total_found": len(results),
            "filters_applied": {
                "status": status, "name_contains": name_contains,
                "cost_min_dollars": cost_min, "cost_max_dollars": cost_max
            }
        }
    except GoogleAdsException as ex:
        return {"status": "error", "message": str(ex.failure.errors[0].message)}

def create_experiment(client, customer_id, name, base_campaign_id, description="",
                      traffic_split=50, start_date=None, end_date=None):
    """Create a campaign experiment. traffic_split is percentage to experiment (e.g., 50 = 50%)"""
    experiment_service = client.get_service("ExperimentService")

    operation = client.get_type("ExperimentOperation")
    experiment = operation.create
    experiment.name = name
    experiment.description = description
    experiment.suffix = "[experiment]"
    experiment.type_ = client.enums.ExperimentTypeEnum.SEARCH_CUSTOM
    experiment.status = client.enums.ExperimentStatusEnum.SETUP

    if start_date:
        experiment.start_date = start_date
    if end_date:
        experiment.end_date = end_date

    try:
        response = experiment_service.mutate_experiments(
            customer_id=customer_id,
            operations=[operation]
        )
        resource_name = response.results[0].resource_name

        # Both arms have to be created in one request. Google then makes a draft campaign for the treatment arm.
        control = client.get_type("ExperimentArmOperation")
        control.create.experiment = resource_name
        control.create.name = "Control"
        control.create.control = True
        control.create.traffic_split = 100 - traffic_split
        control.create.campaigns.append(f"customers/{customer_id}/campaigns/{base_campaign_id}")

        treatment = client.get_type("ExperimentArmOperation")
        treatment.create.experiment = resource_name
        treatment.create.name = "Treatment"
        treatment.create.control = False
        treatment.create.traffic_split = traffic_split

        client.get_service("ExperimentArmService").mutate_experiment_arms(
            customer_id=customer_id,
            operations=[control, treatment]
        )
        return {
            "status": "success",
            "message": f"Experiment '{name}' created in SETUP status",
            "resource_name": resource_name,
            "next_steps": [
                "1. Change the treatment arm's draft campaign in Google Ads",
                "2. Schedule the experiment in Google Ads"
            ]
        }
    except GoogleAdsException as ex:
        return {"status": "error", "message": str(ex.failure.errors[0].message)}

def get_experiment_results(client, customer_id, experiment_id, date_range="LAST_30_DAYS"):
    """Get experiment performance comparison. All costs returned in dollars."""
    ga_service = client.get_service("GoogleAdsService")

    arms_query = f"""
        SELECT
            experiment_arm.name,
            experiment_arm.control,
            experiment_arm.traffic_split,
            experiment_arm.campaigns
        FROM experiment_arm
        WHERE experiment_arm.experiment = 'customers/{customer_id}/experiments/{experiment_id}'
    """

    try:
        arms = []
        for row in ga_service.search(customer_id=customer_id, query=arms_query):
            arm = {
                "name": row.experiment_arm.name,
                "is_control": row.experiment_arm.control,
                "traffic_split": row.experiment_arm.traffic_split,
                "impressions": 0, "clicks": 0, "cost": 0, "conversions": 0, "conversions_value": 0
            }
            # Arms have no metrics of their own; they come from each arm's campaigns.
            campaign_ids = [c.split("/")[-1] for c in row.experiment_arm.campaigns]
            if campaign_ids:
                metrics_query = f"""
                    SELECT
                        metrics.impressions,
                        metrics.clicks,
                        metrics.cost_micros,
                        metrics.conversions,
                        metrics.conversions_value
                    FROM campaign
                    WHERE campaign.id IN ({", ".join(campaign_ids)}) AND {date_clause(date_range)}
                """
                for campaign_row in ga_service.search(customer_id=customer_id, query=metrics_query):
                    metrics = campaign_row.metrics
                    arm["impressions"] += metrics.impressions
                    arm["clicks"] += metrics.clicks
                    arm["cost"] += metrics.cost_micros / MICROS
                    arm["conversions"] += metrics.conversions
                    arm["conversions_value"] += metrics.conversions_value
            arm["ctr"] = round(arm["clicks"] / arm["impressions"] * 100, 2) if arm["impressions"] else 0
            arm["avg_cpc"] = round(arm["cost"] / arm["clicks"], 2) if arm["clicks"] else 0
            for key in ("cost", "conversions", "conversions_value"):
                arm[key] = round(arm[key], 2)
            arms.append(arm)

        control = next((a for a in arms if a["is_control"]), None)
        treatment = next((a for a in arms if not a["is_control"]), None)

        lift = None
        if control and treatment and control["conversions"] > 0:
            conv_lift = ((treatment["conversions"] - control["conversions"]) / control["conversions"]) * 100
            lift = {
                "conversion_lift_percent": round(conv_lift, 2),
                "control_conversions": control["conversions"],
                "treatment_conversions": treatment["conversions"],
                "note": "Raw difference. Only a fair comparison when both arms get the same traffic."
            }

        return {
            "status": "success",
            "experiment_id": experiment_id,
            "date_range": date_range,
            "arms": arms,
            "lift_analysis": lift,
            "note": "All cost values are in dollars"
        }
    except GoogleAdsException as ex:
        return {"status": "error", "message": str(ex.failure.errors[0].message)}

def end_experiment(client, customer_id, experiment_id, apply_changes=False):
    """End experiment. If apply_changes=True, copies the treatment's changes to the original campaign."""
    experiment_service = client.get_service("ExperimentService")
    resource_name = f"customers/{customer_id}/experiments/{experiment_id}"

    try:
        if apply_changes:
            experiment_service.promote_experiment(resource_name=resource_name)
            message = "Promotion started. Google applies the changes in the background."
        else:
            experiment_service.end_experiment(experiment=resource_name)
            message = "Experiment ended (changes discarded)"
        return {"status": "success", "message": message, "resource_name": resource_name}
    except GoogleAdsException as ex:
        return {"status": "error", "message": str(ex.failure.errors[0].message)}

def run(action, search=None, customer_id=None, experiment_id=None, name=None,
        base_campaign_id=None, description=None, traffic_split=50,
        start_date=None, end_date=None, apply_changes=False,
        status=None, campaign_ids=None, name_contains=None,
        cost_min=None, cost_max=None, date_range="LAST_30_DAYS", limit=100):

    client = get_client()
    cid = resolve_customer_id(client, search, customer_id)

    if action == "list_experiments":
        return list_experiments(client, cid, status, campaign_ids, name_contains,
                               cost_min, cost_max, date_range, limit)

    elif action == "create_experiment":
        if not name or not base_campaign_id:
            return {"status": "error", "message": "name and base_campaign_id required"}
        return create_experiment(client, cid, name, base_campaign_id, description or "",
                                traffic_split, start_date, end_date)

    elif action == "get_experiment_results":
        if not experiment_id:
            return {"status": "error", "message": "experiment_id required"}
        return get_experiment_results(client, cid, experiment_id, date_range)

    elif action == "end_experiment":
        if not experiment_id:
            return {"status": "error", "message": "experiment_id required"}
        return end_experiment(client, cid, experiment_id, apply_changes)

    elif action == "promote_experiment":
        if not experiment_id:
            return {"status": "error", "message": "experiment_id required"}
        return end_experiment(client, cid, experiment_id, apply_changes=True)

    else:
        return {"status": "error", "message": f"Unknown action: {action}. Use: list_experiments, create_experiment, get_experiment_results, end_experiment, promote_experiment"}
