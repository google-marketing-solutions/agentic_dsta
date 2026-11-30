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

variable "project_id" {
  description = "The GCP project ID for the development environment"
  type        = string
}

variable "region" {
  description = "The GCP region for resources"
  type        = string
  default     = "us-central1"
}

variable "environment" {
  description = "Deployment environment ('dev', 'staging', or 'prod'). allow_unauthenticated = true is refused outside 'dev'."
  type        = string
  default     = "prod"

  validation {
    condition     = contains(["dev", "staging", "prod"], lower(var.environment))
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "location" {
  description = "The location/region for Cloud Run service (defaults to var.region)"
  type        = string
  default     = "" # If empty, var.region will be used
}

variable "resource_prefix" {
  description = "A prefix for all resource names"
  type        = string
  default     = "agentic-dsta"
}

variable "service_name" {
  description = "The name of the Cloud Run service"
  type        = string
  default     = null
}

variable "image_url" {
  description = "The URL of the container image in Artifact Registry. Set by CI/CD."
  type        = string
  default     = ""
}

variable "container_port" {
  description = "Port the container listens on"
  type        = number
  default     = 8080
}

variable "allow_unauthenticated" {
  description = "If true, allows unauthenticated invocations to the Cloud Run service. Refused outside dev environments."
  type        = bool
  default     = false
}

variable "service_account_email" {
  description = "Service account email for the Cloud Run service instance. If not provided, a dedicated SA will be created."
  type        = string
  default     = ""
}

variable "run_sa_account_id" {
  description = "The account id for the Cloud Run service account"
  type        = string
  default     = null
}

variable "run_sa_display_name" {
  description = "The display name for the Cloud Run service account"
  type        = string
  default     = "Agentic DSTA Cloud Run Runner"
}

variable "enabled_apis" {
  description = "The list of APIs to enable"
  type        = list(string)
  default = [
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "iamcredentials.googleapis.com",
    "compute.googleapis.com",
    "secretmanager.googleapis.com",
    "firestore.googleapis.com",
    "apihub.googleapis.com",
    "aiplatform.googleapis.com",
    "iap.googleapis.com",
    "googleads.googleapis.com",
    "pollen.googleapis.com",
    "weather.googleapis.com",
  ]
}

variable "run_sa_roles" {
  description = "The list of IAM roles for the Cloud Run service account"
  type        = list(string)
  default = [
    "roles/datastore.user",
    "roles/apihub.editor",
    "roles/aiplatform.user",
    "roles/secretmanager.secretAccessor",
    "roles/run.invoker"
  ]
}



variable "scheduler_sa_account_id" {
  description = "The account id for the scheduler service account"
  type        = string
  default     = null
}

variable "scheduler_sa_display_name" {
  description = "The display name for the scheduler service account"
  type        = string
  default     = "DSTA Scheduler SA"
}

# --- Firestore Variables ---

variable "firestore_database_name" {
  description = "The name of the Firestore database"
  type        = string
  default     = null
}

variable "firestore_database_type" {
  description = "The type of the Firestore database"
  type        = string
  default     = "FIRESTORE_NATIVE"
}

# --- Artifact Registry Variables ---

variable "artifact_repository_id" {
  description = "The ID of the Artifact Registry repository"
  type        = string
  default     = null
}

# --- API Hub Variables ---

# --- GCP APIs ---
variable "gcp_apis" {
  description = "List of GCP APIs to enable for the project."
  type        = list(string)
  default = [
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "iamcredentials.googleapis.com",
    "compute.googleapis.com",
    "secretmanager.googleapis.com",
    "firestore.googleapis.com",
    "apihub.googleapis.com",
    "aiplatform.googleapis.com",
    "iap.googleapis.com",
    "googleads.googleapis.com",
    "pollen.googleapis.com",
    "weather.googleapis.com",
    "cloudscheduler.googleapis.com",
  ]
}


# --- Service Accounts and IAM ---



# --- Artifact Registry Variables ---
variable "artifact_repository_description" {
  description = "The description of the Artifact Registry repository"
  type        = string
  default     = "Docker repository for Agentic DSTA"
}

variable "artifact_repository_format" {
  description = "The format of the Artifact Registry repository"
  type        = string
  default     = "DOCKER"
}

# --- API Hub Variables ---
variable "apihub_specs_dir" {
  description = "Path to the directory containing OpenAPI specs for API Hub"
  type        = string
  default     = "../config/specs"
}

# --- Cloud Run Variables ---
variable "run_service_default_image_url" {
  description = "Default image URL to use for Cloud Run if image_url is not provided."
  type        = string
  default     = "gcr.io/cloudrun/hello"
}

variable "run_service_env_vars" {
  description = "Environment variables to set in the Cloud Run container. GOOGLE_CLOUD_PROJECT and GOOGLE_CLOUD_LOCATION will be overridden with TF values."
  type        = map(string)
  default = {
    GOOGLE_GENAI_USE_VERTEXAI = "True"
  }
}

# --- Auth Control Variables ---
variable "google_ads_force_user_creds" {
  description = "Set to 'true' to always use user credentials from Secret Manager for Google Ads."
  type        = string
  default     = "false"
}

variable "sa360_force_user_creds" {
  description = "Set to 'true' to always use user credentials from Secret Manager for SA360."
  type        = string
  default     = "false"
}

# --- Scheduler Variables ---

variable "sa_run_sse_scheduler_job_name" {
  description = "Name of sa-run-sse-job scheduler job."
  type        = string
  default     = null
}

variable "sa_run_sse_scheduler_job_description" {
  description = "Description of sa-run-sse-job scheduler job."
  type        = string
  default     = "Run analysis task for decision_agent using agentic-dsta-sa"
}

variable "googleads_scheduler_schedule" {
  description = "Schedule for Google Ads scheduler job."
  type        = string
  default     = "*/8 * * * *"
}

variable "sa360_scheduler_schedule" {
  description = "Schedule for SA360 scheduler job."
  type        = string
  default     = "*/8 * * * *"
}

variable "sa_run_sse_scheduler_job_timezone" {
  description = "Timezone of sa-run-sse-job scheduler job."
  type        = string
  default     = "UTC"
}

variable "sa_run_sse_scheduler_job_attempt_deadline" {
  description = "Attempt deadline of sa-run-sse-job scheduler job."
  type        = string
  default     = "180s"
}



variable "customer_id" {
  description = "The customer ID for the scheduler job payload."
  type        = string
  default     = ""
}

variable "googleads_customer_id" {
  description = "The Google Ads customer ID for the scheduler job payload."
  type        = string
  default     = ""
}

variable "sa360_customer_id" {
  description = "The SA360 customer ID for the scheduler job payload."
  type        = string
  default     = ""
}

variable "telemetry_opt_in" {
  description = "Whether Telemetry Hub usage tracking via Tadau is enabled."
  type        = bool
  default     = true
}

variable "opportunity_id" {
  description = "Optional Connect Sales Opportunity ID associated with this deployment."
  type        = string
  default     = ""
}

variable "googleads_mcc_id" {
  description = "Optional Google Ads Manager (MCC) ID associated with this deployment."
  type        = string
  default     = ""
}

# --- Secrets ---
# Secrets are now managed by the deploy.sh script and read directly by the secret_manager module
variable "apihub_vertex_location" {
  description = "The multi-region for API Hub Vertex AI Search data (e.g., 'us' or 'eu')."
  type        = string
  default     = "us"
}

variable "additional_secrets" {
  description = "A list of additional secret names to be created and managed for custom APIs."
  type        = list(string)
  default     = []
}

variable "account_email" {
  description = "The service account email to use for API Hub initialization."
  type        = string
}

variable "access_token" {
  description = "The access token to use for API Hub initialization."
  type        = string
  sensitive   = true
}

variable "secret_values" {
  description = "A map of secret names to their values, provided by the deploy script."
  type        = map(string)
  sensitive   = true
}



