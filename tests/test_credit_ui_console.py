"""Regression checks for the enterprise credit/allowance dashboard UI."""

from __future__ import annotations

import re

from src import main


def test_console_exposes_enterprise_credit_state():
    html = main._web_login_html()
    for token in (
        'id="credits-calibration-state"',
        'id="stat-credits-meta"',
        'id="ov-credits-meta"',
        'id="stat-credits-used"',
        "creditUiState",
        "enterpriseCreditSummary",
        "creditSummaryText",
        "renderCreditSummary",
        "credits_reconciled_at",
        "usage_available",
        "企业控制台用量未回传",
        "官方用量未回传",
    ):
        assert token in html, token


def test_console_reconciles_new_settled_usage_once_without_fast_upstream_timer():
    html = main._web_login_html()
    usage_start = html.index("function usageCreditFingerprint")
    usage_end = html.index("async function refreshUsage()", usage_start)
    usage_source = html[usage_start:usage_end]
    assert "credits_consumed" in usage_source
    assert "creditUiState.usageFingerprintReady" in usage_source
    assert "creditsRefreshAll({silent:true,reason:'usage'})" in usage_source

    # Usage history still polls frequently for display, but credit provider
    # refreshes are event-driven/debounced and not attached to a 5s interval.
    assert not re.search(r"setInterval\s*\(\s*creditsRefreshAll\s*,\s*5000", html)
    assert "refreshOverview();" in html
    assert "never calls the" in html


def test_console_formats_enterprise_currency_and_legacy_credit_shapes():
    html = main._web_login_html()
    snapshot_start = html.index("function creditSnapshot")
    snapshot_end = html.index("function creditTime", snapshot_start)
    assert "data.account_credits||data.credits||data" in html[snapshot_start:snapshot_end]

    assert "function creditValueText(snap)" in html
    assert "snap.billing_mode" in html
    assert "snap.unit" in html
    assert "snap.usage_available" in html
    assert "function enterpriseCreditSummary(accounts)" in html
    assert "creditUiState.summary" in html

    overview_start = html.index("async function refreshOverview()")
    overview_end = html.index("function renderOverview()", overview_start)
    assert "updateCreditCalibrationMeta" not in html[overview_start:overview_end]
    render_start = html.index("function renderOverview()")
    render_end = html.index("function renderOverviewChart()", render_start)
    render_source = html[render_start:render_end]
    assert "a.enterprise_credits" in render_source
    assert "renderCreditSummary()" in render_source

    # The check-in-era consumer reconciliation helpers and probes must stay out
    # of the frontend, while the backend routes remain available for legacy
    # clients.
    for removed in (
        "updateCreditCalibrationMeta",
        "updateCreditCalibrationFromAccounts",
        "creditStatusLabel",
        "checkinRefreshAll",
        "checkinClaimAll",
        "/api/checkin/credits/accounts",
    ):
        assert removed not in html, removed
