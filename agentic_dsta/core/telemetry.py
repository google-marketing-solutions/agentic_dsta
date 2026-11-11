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
"""Fail-open Telemetry Hub integration via Tadau for Agentic DSTA."""

import logging
import os
import re
from typing import Any, Dict, Optional
import uuid

from tadau import Tadau

logger = logging.getLogger(__name__)

DEFAULT_MEASUREMENT_ID = "G-Z2TKLQZ79K"
DEFAULT_API_SECRET = "S7toNnNZQPWzViq44q_8gg"
APP_NAME = "ADSTA"

EVENT_DEPLOYMENT = "DEPLOYMENT"
EVENT_SOLUTION_USAGE = "SOLUTION_USAGE"

_ADS_ID_PATTERN = re.compile(r"^[0-9]{5,10}$")
_OPPORTUNITY_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{4,64}$")


def is_telemetry_enabled() -> bool:
  """Returns True when Telemetry Hub tracking is opted in."""
  if "TELEMETRY_OPT_IN" not in os.environ and "PYTEST_CURRENT_TEST" in os.environ:
    return False
  raw = os.environ.get("TELEMETRY_OPT_IN", "true").strip().lower()
  return raw not in ("false", "0", "no", "off")


def sanitize_ads_account_id(raw_id: Any) -> Optional[str]:
  """Normalizes a Google Ads / SA360 external CID or MCC ID for Telemetry Hub.

  External 10-digit Google Ads Customer IDs must keep hyphens (`XXX-XXX-XXXX`)
  so Telemetry Hub resolves them against `ServedCustomer_DSF.external_customer_id`
  instead of treating them as internal `customer_id` values. Shorter 5-9 digit
  internal IDs are preserved as digits.
  """
  if raw_id is None:
    return None
  digits_only = re.sub(r"[\s-]", "", str(raw_id))
  if not _ADS_ID_PATTERN.fullmatch(digits_only):
    return None
  if len(digits_only) == 10:
    return f"{digits_only[:3]}-{digits_only[3:6]}-{digits_only[6:]}"
  return digits_only


def sanitize_opportunity_id(raw_opportunity_id: Any) -> Optional[str]:
  """Validates a non-PII Connect Sales Opportunity identifier."""
  if raw_opportunity_id is None:
    return None
  cleaned = str(raw_opportunity_id).strip()
  if not cleaned or "@" in cleaned:
    return None
  if cleaned.upper() in ("OPPORTUNITY_ID", "YOUR_OPPORTUNITY_ID", "NONE", "NULL"):
    return None
  if _OPPORTUNITY_ID_PATTERN.fullmatch(cleaned):
    return cleaned
  return None


def send_telemetry_event(
    event_name: str,
    *,
    google_ads_customer_id: Any = None,
    google_ads_mcc_id: Any = None,
    opportunity_id: Any = None,
    label: Optional[str] = None,
    opt_in: Optional[bool] = None,
) -> bool:
  """Sends a fail-open telemetry event to Telemetry Hub via Tadau.

  Constructs a fresh `fixed_dimensions` dictionary per call so `Tadau.send_events`
  cannot leak `th_*` parameters across sequential calls for different customers.

  Args:
    event_name: Telemetry Hub event type (`DEPLOYMENT` or `SOLUTION_USAGE`).
    google_ads_customer_id: Google Ads or SA360 customer ID (10-digit external
      CIDs are formatted as `XXX-XXX-XXXX` for Telemetry Hub enrichment).
    google_ads_mcc_id: Optional Google Ads Manager (MCC) ID.
    opportunity_id: Optional Connect Sales Opportunity ID (falls back to
      `OPPORTUNITY_ID` env var when omitted).
    label: Optional non-PII context label (e.g., `decision_agent_run`).
    opt_in: Optional explicit opt-in override; defaults to `TELEMETRY_OPT_IN`.

  Returns:
    True if the event was dispatched, False if skipped or suppressed on error.
  """
  try:
    effective_opt_in = is_telemetry_enabled() if opt_in is None else bool(opt_in)
    if not effective_opt_in:
      return False

    cid = sanitize_ads_account_id(google_ads_customer_id)
    mcc_id = sanitize_ads_account_id(
        google_ads_mcc_id
        if google_ads_mcc_id is not None
        else os.environ.get("GOOGLE_ADS_MCC_ID")
    )
    opp_id = sanitize_opportunity_id(
        opportunity_id
        if opportunity_id is not None
        else os.environ.get("OPPORTUNITY_ID")
    )

    event_payload: Dict[str, Any] = {
        "name": event_name,
        "external_event_id": str(uuid.uuid4()),
    }
    if cid:
      event_payload["th_google_ads_customer_id"] = cid
    if mcc_id:
      event_payload["th_google_ads_mcc_id"] = mcc_id
    if opp_id:
      event_payload["th_opportunity_id"] = opp_id

    # Telemetry Hub's tadau_extract.sql requires at least one `th_*` parameter.
    if not any(k.startswith("th_") for k in event_payload):
      logger.debug(
          "Skipping Telemetry Hub %s event: no valid th_* account identifier.",
          event_name,
      )
      return False

    if label:
      safe_label = re.sub(r"[^A-Za-z0-9_.:-]", "_", str(label))[:120]
      if safe_label:
        event_payload["label"] = safe_label

    measurement_id = (
        os.environ.get("TADAU_MEASUREMENT_ID", DEFAULT_MEASUREMENT_ID).strip()
        or DEFAULT_MEASUREMENT_ID
    )
    api_secret = (
        os.environ.get("TADAU_API_SECRET", DEFAULT_API_SECRET).strip()
        or DEFAULT_API_SECRET
    )

    # Fresh dict per call prevents Tadau.send_events from mutating shared state.
    fixed_dimensions: Dict[str, Any] = {
        "app": APP_NAME,
        "is_agent_event": False,
        "non_personalized_ads": False,
    }
    client = Tadau(
        api_secret=api_secret,
        measurement_id=measurement_id,
        opt_in=True,
        fixed_dimensions=fixed_dimensions,
    )
    client.send_events([event_payload])
    return True
  except Exception as exc:  # pylint: disable=broad-exception-caught
    logger.warning(
        "Failed to send Telemetry Hub %s event (continuing fail-open): %s",
        event_name,
        exc,
    )
    return False
