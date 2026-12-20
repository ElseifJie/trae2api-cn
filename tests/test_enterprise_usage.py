"""The enterprise console exposes a seat pool instead of consumer credits."""

from __future__ import annotations

from src import main, trae_client


def _quota(**overrides):
    quota = {
        "tenant_id": "t-1",
        "user_id": "u-1",
        "seat_pool_currency_quota": 100,
        "system_model_quota_granularity": "all",
        "paygo_currency_quota": 9_999_999_999,
        "seat_pool_token_quota": 5000,
        "paygo_token_quota": 9_999_999_999,
    }
    quota.update(overrides)
    return {"code": 0, "message": "success", "user_model_quota": quota}


def _user(product_type=430):
    return {
        "code": 0,
        "Data": {
            "UserInfo": {"UserID": "u-1", "Name": "测试用户"},
            "ProductType": product_type,
            "ProductTypeName": "企业领航套餐",
        },
    }


def _usage(details=None):
    return {
        "code": 0,
        "message": "success",
        "enterprise_model_usages": [],
        "user_usage_list": [
            {
                "tenant_id": "t-1",
                "user_id": "u-1",
                "in_seat_detail": {
                    "chat_usage_details": details,
                    "cue_token_usage": 0,
                },
                "seat_total_cost_currency": None,
                "extra_total_cost_currency": None,
            }
        ],
    }


def test_currency_seat_pool_reports_quota_without_inventing_usage():
    snapshot = trae_client.parse_enterprise_usage_snapshot(
        _quota(),
        _usage(None),
        {"code": 0, "Data": {"ResetTime": -28_800_000, "PayAsYouGoUsed": 0}},
        _user(),
        account_id="u-1",
    )

    assert snapshot["billing_mode"] == "currency"
    assert snapshot["unit"] == "CNY"
    assert snapshot["seat_limit"] == 100
    assert snapshot["seat_used"] is None
    assert snapshot["seat_remaining"] is None
    assert snapshot["usage_available"] is False
    assert snapshot["plan_name"] == "企业领航套餐"
    assert snapshot["user_name"] == "测试用户"
    assert snapshot["paygo_unlimited"] is True
    assert snapshot["reset_at"] is None
    credits = snapshot["account_credits"]
    assert credits["total_limit"] == 100
    assert credits["used"] is None
    assert credits["remaining"] is None
    assert credits["billing_mode"] == "currency"
    assert credits["unit"] == "CNY"
    assert credits["enterprise"] is True
    assert credits["reconcile_status"] == "usage_unavailable"


def test_currency_seat_pool_sums_current_user_usage_only():
    usage = _usage(
        [
            {"config_name": "glm-5.3", "total_cost_currency": "1.25"},
            {"config_name": "step-5", "total_cost_currency": 2.5},
        ]
    )
    # An administrator's answer can contain other seats; only the bound seat
    # is attributed to this account.
    usage["user_usage_list"].append(
        {
            "user_id": "u-2",
            "in_seat_detail": {
                "chat_usage_details": [{"total_cost_currency": 999}]
            },
        }
    )
    snapshot = trae_client.parse_enterprise_usage_snapshot(
        _quota(), usage, None, _user(), account_id="u-1"
    )
    assert snapshot["seat_used"] == 3.75
    assert snapshot["seat_remaining"] == 96.25
    assert snapshot["usage_available"] is True
    assert snapshot["account_credits"]["remaining"] == 96.25
    assert snapshot["account_credits"]["usage_available"] is True


def test_token_metered_tenant_uses_wan_token_quota():
    quota = _quota(
        seat_pool_token_quota=5000,
        seat_pool_currency_quota=100,
        paygo_token_quota=9_999_999_999,
    )
    usage = _usage(
        [
            {"total_token_usage": 100_000_000},
            {"total_token_usage": 50_000_000},
        ]
    )
    snapshot = trae_client.parse_enterprise_usage_snapshot(
        quota, usage, None, _user(product_type=310), account_id="u-1"
    )
    assert snapshot["billing_mode"] == "tokens"
    assert snapshot["unit"] == "tokens"
    assert snapshot["seat_limit"] == 50_000_000
    assert snapshot["seat_used"] == 150_000_000
    assert snapshot["seat_remaining"] == 0


def test_overview_summary_uses_enterprise_seat_pool():
    snapshot = trae_client.parse_enterprise_usage_snapshot(
        _quota(),
        _usage([{"total_cost_currency": 12.5}]),
        None,
        _user(),
        account_id="u-1",
    )
    summary = main._enterprise_credit_summary(
        [{"account_credits": snapshot["account_credits"]}]
    )
    assert summary is not None
    assert summary["mode"] == "enterprise"
    assert summary["unit"] == "CNY"
    assert summary["limit"] == 100
    assert summary["used"] == 12.5
    assert summary["used_known"] is True
    assert summary["remaining"] == 87.5
    assert summary["plan"] == "企业领航套餐"
    assert summary["usage_available"] is True


def test_overview_summary_keeps_unknown_usage_unknown():
    snapshot = trae_client.parse_enterprise_usage_snapshot(
        _quota(), _usage(None), None, _user(), account_id="u-1"
    )
    summary = main._enterprise_credit_summary(
        [{"account_credits": snapshot["account_credits"]}]
    )
    assert summary is not None
    assert summary["limit"] == 100
    assert summary["used"] is None
    assert summary["remaining"] is None
    assert summary["used_known"] is False
    assert summary["usage_available"] is False


def test_dashboard_display_formats_and_enterprise_detection():
    assert main._is_enterprise_account_record(
        {"host": "https://console.enterprise.trae.cn/authorization"}
    )
    assert not main._is_enterprise_account_record({"host": "https://www.trae.cn"})
    assert main._credit_display_text(
        {
            "billing_mode": "currency",
            "unit": "CNY",
            "total_limit": 100,
            "used": None,
            "remaining": None,
        }
    ) == "额度 ¥100.00"
    assert main._credit_display_text(
        {
            "billing_mode": "currency",
            "unit": "CNY",
            "total_limit": 100,
            "used": 12.5,
            "remaining": 87.5,
        }
    ) == "剩 ¥87.50 / ¥100.00"
