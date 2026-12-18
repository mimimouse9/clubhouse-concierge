"""Application configuration and Google Secret Manager resolution.

No API keys, GCP project IDs, or credentials are hardcoded in this module.
All runtime configuration is supplied through environment variables (or a
gitignored ``.env`` file locally) and, in production, fetched from Google
Cloud Secret Manager via Application Default Credentials (ADC).
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def fetch_secret_value(project_id: str, secret_name: str, version: str = "latest") -> str:
    """Retrieve a secret payload from Google Cloud Secret Manager.

    Args:
        project_id: Target GCP project ID owning the secret.
        secret_name: Short name of the secret in Secret Manager.
        version: Secret version identifier (defaults to ``"latest"``).

    Returns:
        The UTF-8 decoded secret payload stripped of trailing whitespace.

    Raises:
        RuntimeError: If the Secret Manager client cannot access the secret.
    """
    try:
        from google.cloud import secretmanager  # type: ignore[import-untyped]

        client = secretmanager.SecretManagerServiceClient()
        resource_name = f"projects/{project_id}/secrets/{secret_name}/versions/{version}"
        response = client.access_secret_version(request={"name": resource_name})
        return response.payload.data.decode("utf-8").strip()
    except Exception as exc:  # pragma: no cover - requires live GCP IAM
        raise RuntimeError(
            f"Unable to read secret '{secret_name}' from Secret Manager "
            f"in project '{project_id}'. Verify IAM role "
            f"'roles/secretmanager.secretAccessor' and ADC credentials."
        ) from exc


class Settings(BaseSettings):
    """Validated runtime settings for Clubhouse Concierge."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["local", "production"] = Field(default="local")
    app_name: str = Field(default="clubhouse_concierge")
    log_level: str = Field(default="INFO")

    # Model backend (Vertex AI uses ADC and requires no static API key)
    google_genai_use_vertexai: bool = Field(default=True)
    google_cloud_project: str = Field(default="")
    google_cloud_location: str = Field(default="us-east4")
    google_api_key: str = Field(default="")
    secret_manager_gemini_api_key: str = Field(default="")

    # Strategic model routing: fast Flash for parallel retrieval & self-eval,
    # Pro for orchestration, synthesis, and nuanced planning.
    model_fast: str = Field(default="gemini-3.5-flash")
    model_pro: str = Field(default="gemini-3.1-pro-preview")

    # ADK conversation compaction
    compaction_interval: int = Field(default=4, ge=1)
    compaction_overlap: int = Field(default=1, ge=0)
    compaction_token_threshold: int = Field(default=6000, ge=500)

    # Vertex AI Agent Engine managed sessions & Memory Bank
    vertex_agent_engine_id: str = Field(default="")

    # Persistent store for saved courses, booking holds, and golfer profile
    storage_backend: Literal["firestore", "local_json"] = Field(default="local_json")
    firestore_database: str = Field(default="(default)")
    local_data_dir: str = Field(default=".local_data")

    # Observability & PII redaction
    enable_cloud_dlp: bool = Field(default=False)
    enable_cloud_trace: bool = Field(default=False)

    # Public API etiquette header (OpenStreetMap Nominatim requires a User-Agent)
    public_api_user_agent: str = Field(
        default="ClubhouseConcierge/1.0 (+https://github.com/example/clubhouse-concierge)"
    )

    # HTTP server
    port: int = Field(default=8080, ge=1, le=65535)
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def has_gcp_project(self) -> bool:
        """Return True when a real (non-placeholder) GCP project ID is set."""
        return bool(
            self.google_cloud_project
            and self.google_cloud_project != "your-gcp-project-id"
        )

    def resolve_api_credentials(self) -> None:
        """Hydrate environment variables required by google-genai / ADK.

        When using Vertex AI (recommended on GCP), Application Default
        Credentials are used automatically with no API key required. When using
        the Gemini Developer API, this fetches the key from Google Secret
        Manager if ``SECRET_MANAGER_GEMINI_API_KEY`` is configured.
        """
        os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = (
            "TRUE" if self.google_genai_use_vertexai else "FALSE"
        )
        if self.has_gcp_project:
            os.environ["GOOGLE_CLOUD_PROJECT"] = self.google_cloud_project
        os.environ["GOOGLE_CLOUD_LOCATION"] = self.google_cloud_location

        if (
            not self.google_genai_use_vertexai
            and not self.google_api_key
            and self.secret_manager_gemini_api_key
            and self.has_gcp_project
        ):
            secret_val = fetch_secret_value(
                self.google_cloud_project,
                self.secret_manager_gemini_api_key,
            )
            os.environ["GOOGLE_API_KEY"] = secret_val
            self.google_api_key = secret_val
        elif not self.google_genai_use_vertexai and self.google_api_key:
            os.environ["GOOGLE_API_KEY"] = self.google_api_key


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached singleton ``Settings`` instance."""
    settings = Settings()
    settings.resolve_api_credentials()
    return settings
