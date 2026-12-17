# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Hermetic unit tests for ADSTA Telemetry Hub (Tadau) integration."""

import asyncio
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

sys.path.append(os.getcwd())

from agentic_dsta.core import telemetry


def test_sanitize_ads_account_id():
  assert telemetry.sanitize_ads_account_id("123-456-7890") == "123-456-7890"
  assert telemetry.sanitize_ads_account_id("1234567890") == "123-456-7890"
  assert telemetry.sanitize_ads_account_id(4086619433) == "408-661-9433"
  assert telemetry.sanitize_ads_account_id(61486603) == "61486603"
  assert telemetry.sanitize_ads_account_id("GOOGLE_ADS_CUSTOMER_ID") is None
  assert telemetry.sanitize_ads_account_id("12") is None
  assert telemetry.sanitize_ads_account_id(None) is None


def test_sanitize_opportunity_id_rejects_pii_and_placeholders():
  assert telemetry.sanitize_opportunity_id("88442211") == "88442211"
  assert telemetry.sanitize_opportunity_id("op_1234") == "op_1234"
  assert telemetry.sanitize_opportunity_id("user@google.com") is None
  assert telemetry.sanitize_opportunity_id("OPPORTUNITY_ID") is None
  assert telemetry.sanitize_opportunity_id("") is None


@patch("agentic_dsta.core.telemetry.Tadau")
def test_send_telemetry_event_dispatches_clean_payload(mock_tadau_cls, monkeypatch):
  monkeypatch.setenv("TELEMETRY_OPT_IN", "true")
  monkeypatch.delenv("OPPORTUNITY_ID", raising=False)
  monkeypatch.delenv("GOOGLE_ADS_MCC_ID", raising=False)
  mock_instance = MagicMock()
  mock_tadau_cls.return_value = mock_instance

  sent = telemetry.send_telemetry_event(
      telemetry.EVENT_SOLUTION_USAGE,
      google_ads_customer_id="408-661-9433",
      google_ads_mcc_id="998-877-6655",
      opportunity_id="90123456",
      label="decision_agent_run_googleads",
  )

  assert sent is True
  mock_tadau_cls.assert_called_once_with(
      api_secret=telemetry.DEFAULT_API_SECRET,
      measurement_id=telemetry.DEFAULT_MEASUREMENT_ID,
      opt_in=True,
      fixed_dimensions={
          "app": "ADSTA",
          "is_agent_event": False,
          "non_personalized_ads": False,
      },
  )
  dispatched_events = mock_instance.send_events.call_args[0][0]
  assert len(dispatched_events) == 1
  ev = dispatched_events[0]
  assert ev["name"] == "SOLUTION_USAGE"
  assert ev["th_google_ads_customer_id"] == "408-661-9433"
  assert ev["th_google_ads_mcc_id"] == "998-877-6655"
  assert ev["th_opportunity_id"] == "90123456"
  assert ev["label"] == "decision_agent_run_googleads"
  # Verify external_event_id is a valid non-PII UUID
  parsed_uuid = uuid.UUID(ev["external_event_id"])
  assert str(parsed_uuid) == ev["external_event_id"]


@patch("agentic_dsta.core.telemetry.requests", create=True)
def test_no_fixed_dimensions_leakage_across_calls(
    _unused_requests, monkeypatch
):
  """Verifies Tadau's in-place fixed_dimensions mutation cannot leak th_* keys."""
  monkeypatch.setenv("TELEMETRY_OPT_IN", "true")
  monkeypatch.delenv("OPPORTUNITY_ID", raising=False)
  monkeypatch.delenv("GOOGLE_ADS_MCC_ID", raising=False)

  captured_payloads = []

  def fake_post(url, data=None, **kwargs):
    captured_payloads.append((url, data))
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    return resp

  with patch("tadau.measurement_protocol.requests.post", side_effect=fake_post):
    assert telemetry.send_telemetry_event(
        telemetry.EVENT_DEPLOYMENT,
        google_ads_customer_id="1111111111",
        opportunity_id="88888888",
    )
    assert telemetry.send_telemetry_event(
        telemetry.EVENT_SOLUTION_USAGE,
        google_ads_customer_id="2222222222",
    )

  assert len(captured_payloads) == 2
  import json

  first_params = json.loads(captured_payloads[0][1])["events"][0]["params"]
  second_params = json.loads(captured_payloads[1][1])["events"][0]["params"]
  assert first_params["th_opportunity_id"] == "88888888"
  assert first_params["th_google_ads_customer_id"] == "111-111-1111"
  assert second_params["th_google_ads_customer_id"] == "222-222-2222"
  assert "th_opportunity_id" not in second_params


@patch("agentic_dsta.core.telemetry.Tadau")
def test_opt_out_and_missing_account_skip_dispatch(mock_tadau_cls, monkeypatch):
  monkeypatch.setenv("TELEMETRY_OPT_IN", "false")
  assert (
      telemetry.send_telemetry_event(
          telemetry.EVENT_SOLUTION_USAGE,
          google_ads_customer_id="4086619433",
      )
      is False
  )
  mock_tadau_cls.assert_not_called()

  monkeypatch.setenv("TELEMETRY_OPT_IN", "true")
  monkeypatch.delenv("OPPORTUNITY_ID", raising=False)
  monkeypatch.delenv("GOOGLE_ADS_MCC_ID", raising=False)
  assert (
      telemetry.send_telemetry_event(
          telemetry.EVENT_DEPLOYMENT,
          google_ads_customer_id="GOOGLE_ADS_CUSTOMER_ID",
      )
      is False
  )
  mock_tadau_cls.assert_not_called()


@patch("agentic_dsta.core.telemetry.Tadau", side_effect=RuntimeError("network down"))
def test_fail_open_on_client_error(_mock_tadau_cls, monkeypatch):
  monkeypatch.setenv("TELEMETRY_OPT_IN", "true")
  assert (
      telemetry.send_telemetry_event(
          telemetry.EVENT_SOLUTION_USAGE,
          google_ads_customer_id="4086619433",
      )
      is False
  )


def test_decision_agent_emits_solution_usage():
  from agentic_dsta.agents.decision_agent import agent as decision_agent

  mock_fs = MagicMock()
  mock_fs.get_document.side_effect = [
      {"data": {"instruction": "Optimize campaigns daily."}},
      {
          "data": {
              "customerId": 4086619433,
              "logincustomerid": "0987654321",
              "opportunityId": "77665544",
              "campaigns": [{"campaignId": 1122334455, "instruction": "Check pollen"}],
          }
      },
  ]

  async def empty_async_gen(*_args, **_kwargs):
    if False:
      yield None

  mock_runner = MagicMock()
  mock_runner.session_service.create_session = AsyncMock()
  mock_runner.run_async = empty_async_gen

  with (
      patch.object(decision_agent, "FirestoreToolset", return_value=mock_fs),
      patch.object(decision_agent, "create_agent", return_value=MagicMock()),
      patch.object(decision_agent.apps, "App", return_value=MagicMock()),
      patch.object(decision_agent.runners, "InMemoryRunner", return_value=mock_runner),
      patch.object(decision_agent, "send_telemetry_event") as mock_send,
  ):
    asyncio.run(decision_agent.run_decision_agent("4086619433", "GoogleAds"))

  mock_send.assert_called_once_with(
      telemetry.EVENT_SOLUTION_USAGE,
      google_ads_customer_id=4086619433,
      google_ads_mcc_id="0987654321",
      opportunity_id="77665544",
      label="decision_agent_run_googleads",
  )
