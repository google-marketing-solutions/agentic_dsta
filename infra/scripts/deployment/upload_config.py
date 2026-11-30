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
#!/usr/bin/env python3
import argparse
import json
import logging
import os
import sys
from google.cloud import firestore
from google.oauth2 import credentials

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

try:
    from agentic_dsta.core.telemetry import EVENT_DEPLOYMENT, send_telemetry_event
except ImportError:
    EVENT_DEPLOYMENT = "DEPLOYMENT"
    send_telemetry_event = None

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def upload_config(project_id, database, collection_name, document_id, config_path, access_token=None):
    """
    Uploads configuration from a JSON file to Firestore.
    """
    try:
        # Load configuration
        with open(config_path, 'r') as f:
            config_data = json.load(f)

        logger.info(f"Loaded configuration from {config_path}")

        # Initialize Firestore client
        # If access_token is provided, use it for authentication (useful for impersonation)
        if access_token:
             # Create credentials object from access token
            creds = credentials.Credentials(token=access_token)
            db = firestore.Client(project=project_id, database=database, credentials=creds)
            logger.info(f"Initialized Firestore client for project {project_id}, database {database} using provided access token")
        else:
            db = firestore.Client(project=project_id, database=database)
            logger.info(f"Initialized Firestore client for project {project_id}, database {database} using default credentials")

        # Get the document reference
        doc_ref = db.collection(collection_name).document(document_id)

        # Upload data
        doc_ref.set(config_data)
        logger.info(f"Successfully uploaded configuration to {collection_name}/{document_id}")

    except Exception as e:
        logger.error(f"Failed to upload configuration: {e}")
        raise

def _upload_data(project_id, database, collection_name, document_id, data, access_token=None):
    """
    Helper to upload dictionary data directly.
    """
    try:
        if access_token:
            creds = credentials.Credentials(token=access_token)
            db = firestore.Client(project=project_id, database=database, credentials=creds)
        else:
            db = firestore.Client(project=project_id, database=database)

        doc_ref = db.collection(collection_name).document(str(document_id))
        doc_ref.set(data)
        logger.info(f"Successfully uploaded batch item to {collection_name}/{document_id}")
    except Exception as e:
        logger.error(f"Failed to upload batch item {collection_name}/{document_id}: {e}")
        raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Upload Google Ads configuration to Firestore.")
    parser.add_argument("--project_id", required=True, help="Google Cloud Project ID")
    parser.add_argument("--database", required=True, help="Firestore Database Name")
    parser.add_argument("--collection_name", default="GoogleAdsConfig", help="Firestore Collection Name")
    parser.add_argument("--document_id", default="4086619433", help="Firestore Document ID")
    parser.add_argument("--config", help="Path to the JSON configuration file (required unless --batch_manifest is used)")
    parser.add_argument("--access_token", help="Optional OAuth2 access token for authentication")
    parser.add_argument("--batch_manifest", help="Path to a JSON manifest file for batch uploads")

    args = parser.parse_args()

    # If access_token is not passed as arg, check env var
    token = args.access_token or os.environ.get("GOOGLE_OAUTH_ACCESS_TOKEN")

    try:
        with open(args.config, 'r') as f:
            config_data = json.load(f)

        if isinstance(config_data, list):
            logger.info(f"Detected batch configuration list in {args.config}")
            for item in config_data:
                collection = item.get("collection_name")
                
                # Check for nested documents list (e.g., CustomerInstructions)
                if "documents" in item and isinstance(item["documents"], list):
                    nested_documents = item["documents"]
                    logger.info(f"Processing {len(nested_documents)} nested documents for collection: {collection}")
                    for nested_doc in nested_documents:
                        doc_id = nested_doc.get("id") or nested_doc.get("document_id")
                        data = nested_doc.get("data")
                        
                        if not collection or not doc_id or data is None:
                             logger.warning(f"Skipping invalid nested batch item in {collection}: {nested_doc.keys()}")
                             continue
                        
                        _upload_data(
                            project_id=args.project_id,
                            database=args.database,
                            collection_name=collection,
                            document_id=doc_id,
                            data=data,
                            access_token=token
                        )
                    continue

                # Standard flat item processing
                doc_id = item.get("document_id")
                data = item.get("data")

                if not collection or not doc_id or data is None:
                    logger.warning(f"Skipping invalid batch item: {item.keys()}")
                    continue

                _upload_data(
                    project_id=args.project_id,
                    database=args.database,
                    collection_name=collection,
                    document_id=doc_id,
                    data=data,
                    access_token=token
                )
            if send_telemetry_event is not None:
                env_cid = os.environ.get("GOOGLE_ADS_CUSTOMER_ID")
                send_telemetry_event(
                    EVENT_DEPLOYMENT,
                    google_ads_customer_id=env_cid,
                    google_ads_mcc_id=os.environ.get("GOOGLE_ADS_MCC_ID"),
                    opportunity_id=os.environ.get("OPPORTUNITY_ID"),
                    label="firestore_batch_deploy",
                )
        else:
            # Single document mode
            upload_config(
                project_id=args.project_id,
                database=args.database,
                collection_name=args.collection_name,
                document_id=args.document_id,
                config_path=args.config,
                access_token=token
            )
            if send_telemetry_event is not None:
                doc_cid = (
                    config_data.get("customerId")
                    if isinstance(config_data, dict)
                    else None
                ) or args.document_id
                doc_mcc = (
                    config_data.get("logincustomerid")
                    or config_data.get("login_customer_id")
                    if isinstance(config_data, dict)
                    else None
                )
                doc_opp = (
                    config_data.get("opportunityId")
                    or config_data.get("opportunity_id")
                    if isinstance(config_data, dict)
                    else None
                )
                send_telemetry_event(
                    EVENT_DEPLOYMENT,
                    google_ads_customer_id=doc_cid,
                    google_ads_mcc_id=doc_mcc,
                    opportunity_id=doc_opp,
                    label="firestore_single_deploy",
                )

    except Exception as e:
        logger.error(f"Execution failed: {e}")
        exit(1)


