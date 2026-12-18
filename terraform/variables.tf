variable "project_id" {
  description = "Personal Google Cloud project ID."
  type        = string
}

variable "region" {
  description = "Primary GCP region (us-east4 supports Vertex AI Agent Engine & Memory Bank GA)."
  type        = string
  default     = "us-east4"
}

variable "firestore_location" {
  description = "Firestore Native database location."
  type        = string
  default     = "us-east4"
}

variable "service_name" {
  description = "Cloud Run service and Artifact Registry repository name."
  type        = string
  default     = "clubhouse-concierge"
}

variable "image_uri" {
  description = "Full container image URI in Artifact Registry."
  type        = string
}

variable "vertex_agent_engine_id" {
  description = "Optional Vertex AI Agent Engine ID for managed Sessions & Memory Bank."
  type        = string
  default     = ""
}

variable "model_fast" {
  description = "Fast Gemini model used for parallel research and self-eval sub-agents."
  type        = string
  default     = "gemini-3.5-flash"
}

variable "model_pro" {
  description = "Pro Gemini model used for coordination and dossier synthesis."
  type        = string
  default     = "gemini-3.1-pro-preview"
}

variable "enable_cloud_dlp" {
  description = "Enable Google Cloud Sensitive Data Protection (DLP) API for PII scrubbing."
  type        = bool
  default     = true
}

variable "enable_cloud_trace" {
  description = "Enable OpenTelemetry export to Google Cloud Trace."
  type        = bool
  default     = true
}

variable "max_instances" {
  description = "Maximum Cloud Run autoscaling instances."
  type        = number
  default     = 3
}

variable "allow_unauthenticated" {
  description = "Allow public HTTPS access to the Cloud Run service (set false for IAM-only)."
  type        = bool
  default     = true
}
