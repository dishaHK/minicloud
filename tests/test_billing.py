from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.billing import HOURLY_RATE, running_seconds

VALID = {"name": "web-1", "region": "ap-south", "plan": "nano-1gb"}


def ev(action, t):
    return SimpleNamespace(action=action, timestamp=t)


# ---------- unit tests for the billing maths ----------
def test_running_seconds_counts_only_running_time():
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    events = [
        ev("create", t0),
        ev("status:running", t0),
        ev("stop", t0 + timedelta(hours=1)),
        ev("status:stopped", t0 + timedelta(hours=1)),
        ev("start", t0 + timedelta(hours=2)),
        ev("status:running", t0 + timedelta(hours=2)),
    ]
    now = t0 + timedelta(hours=2, minutes=30)
    assert running_seconds(events, now) == 3600 + 1800


def test_running_seconds_handles_naive_timestamps():
    t0 = datetime(2026, 1, 1)  # no timezone, like SQLite returns
    events = [ev("status:running", t0), ev("stop", t0 + timedelta(hours=2))]
    assert running_seconds(events, t0 + timedelta(hours=5)) == 7200


def test_running_seconds_with_no_events_is_zero():
    assert running_seconds([]) == 0


# ---------- API tests ----------
def test_usage_requires_key(client):
    assert client.get("/billing/usage").status_code == 401


def test_usage_empty_for_new_user(client, headers):
    body = client.get("/billing/usage", headers=headers).json()
    assert body["instances"] == []
    assert body["total_cost"] == 0
    assert body["monthly_estimate"] == 0


def test_usage_lists_instance_with_plan_price(client, headers):
    client.post("/instances", json=VALID, headers=headers)
    body = client.get("/billing/usage", headers=headers).json()
    assert len(body["instances"]) == 1
    item = body["instances"][0]
    assert item["hourly_rate"] == HOURLY_RATE["nano-1gb"]
    assert item["cost_so_far"] >= 0
    assert body["monthly_estimate"] > 0  # it is running


def test_stopped_instance_has_no_monthly_estimate(client, headers):
    iid = client.post("/instances", json=VALID, headers=headers).json()["id"]
    client.post(f"/instances/{iid}/stop", headers=headers)
    body = client.get("/billing/usage", headers=headers).json()
    assert body["monthly_estimate"] == 0


def test_usage_is_isolated_between_users(client, headers, other_headers):
    client.post("/instances", json=VALID, headers=headers)
    assert client.get("/billing/usage", headers=other_headers).json()["instances"] == []


# ---------- dashboard ----------
def test_dashboard_is_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "MiniCloud" in r.text