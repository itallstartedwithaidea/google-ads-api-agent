"""Runs action files against Google's real message types without any network calls.

`search` records the query and returns one empty row, so reading a field that
does not exist fails. `mutate_*` records the request and returns made-up names.
"""

import importlib.util
import re
import subprocess
from pathlib import Path

from google.ads.googleads.client import GoogleAdsClient
from google.oauth2.credentials import Credentials

ROOT = Path(__file__).resolve().parent.parent
SECRETS = {
    k: "test"
    for p in ("", "GOOGLE_ADS_")
    for k in (f"{p}DEVELOPER_TOKEN", f"{p}CLIENT_ID", f"{p}CLIENT_SECRET", f"{p}REFRESH_TOKEN")
}
SECRETS["GOOGLE_ADS_LOGIN_CUSTOMER_ID"] = "1112223333"

NAMED_RANGES = {
    "TODAY", "YESTERDAY", "LAST_7_DAYS", "LAST_14_DAYS", "LAST_30_DAYS", "LAST_BUSINESS_WEEK",
    "THIS_MONTH", "LAST_MONTH", "THIS_WEEK_SUN_TODAY", "THIS_WEEK_MON_TODAY",
    "LAST_WEEK_SUN_SAT", "LAST_WEEK_MON_SUN",
}


class FakeService:
    def __init__(self, client, name, calls):
        self.client, self.name, self.calls = client, name, calls
        self.real = client._real_get_service(name)

    def _search(self, request=None, customer_id=None, query=None, **_):
        query = query or request["query"] if isinstance(request, dict) else query or request.query
        self.calls.append(("query", re.sub(r"\s+", " ", query).strip()))
        return [self.client.get_type("GoogleAdsRow")]

    def search_stream(self, **kw):
        batch = self.client.get_type("SearchGoogleAdsStreamResponse")
        batch.results.append(self._search(**kw)[0])
        return [batch]

    def __getattr__(self, attr):
        if attr == "search":
            return self._search
        real = getattr(self.real, attr)  # raises if the method does not exist
        if attr.endswith("_path"):
            return real

        def call(request=None, **kw):
            self.calls.append((attr, request or kw))
            response = re.sub(r"(?:^|_)(\w)", lambda m: m[1].upper(), attr) + "Response"
            try:
                out = self.client.get_type(response)
            except Exception:
                return []  # paged results
            operations = kw.get("operations") or getattr(request, "operations", None) or [None]
            if "results" in type(out)._meta.fields:
                for i, _ in enumerate(operations):
                    result = type(out)._meta.fields["results"].message()
                    if hasattr(result, "resource_name"):
                        result.resource_name = f"customers/1234567890/things/{i + 1}"
                    out.results.append(result)
            return out

        return call


def load_action(path, monkeypatch):
    """Loads an action file and returns (module, calls)."""
    calls = []
    monkeypatch.setattr(Credentials, "refresh", lambda self, request: None)
    monkeypatch.setattr(subprocess, "check_call", lambda *a, **k: 0)
    if not hasattr(GoogleAdsClient, "_real_get_service"):
        GoogleAdsClient._real_get_service = GoogleAdsClient.get_service
    monkeypatch.setattr(
        GoogleAdsClient, "get_service", lambda self, name, **k: FakeService(self, name, calls)
    )
    spec = importlib.util.spec_from_file_location(Path(path).stem, ROOT / "actions" / path)
    module = importlib.util.module_from_spec(spec)
    module.secrets = SECRETS
    spec.loader.exec_module(module)
    return module, calls


def unknown_fields(query, client):
    """Names in a GAQL query that the installed API version does not have."""
    bad = [f"DURING {r}" for r in re.findall(r"DURING\s+(\w+)", query) if r not in NAMED_RANGES]
    row = type(client.get_type("GoogleAdsRow"))
    for name in re.findall(r"(?<![\w.'])([a-z_]+(?:\.[a-z0-9_]+)+)", re.sub(r"'[^']*'", "", query)):
        message = row
        for part in name.split("."):
            fields = message._meta.fields if hasattr(message, "_meta") else {}
            field = fields.get(part) or fields.get(part + "_")
            if field is None:
                bad.append(name)
                break
            message = field.message if not isinstance(field.message, str) else None
            message = message or type("Leaf", (), {})
    table = re.search(r"\bFROM\s+(\w+)", query)[1]
    if table not in row._meta.fields:
        bad.append(f"FROM {table}")
    return bad
