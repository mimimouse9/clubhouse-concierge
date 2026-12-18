output "cloud_run_url" {
  description = "Public HTTPS URL of the deployed Clubhouse Concierge service."
  value       = google_cloud_run_v2_service.app.uri
}

output "artifact_registry_repository" {
  description = "Artifact Registry path for pushing container images."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.app_repo.repository_id}"
}

output "runtime_service_account" {
  description = "Least-privilege service account email assigned to Cloud Run."
  value       = google_service_account.runtime.email
}

output "firestore_database" {
  description = "Firestore Native database name."
  value       = google_firestore_database.default.name
}
