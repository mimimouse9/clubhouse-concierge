"""Create a Vertex AI Agent Engine instance for managed Sessions & Memory Bank.

Run this once in your personal GCP project (e.g., from Cloud Shell) after
enabling ``aiplatform.googleapis.com``:

    python scripts/create_agent_engine.py --project YOUR_PROJECT_ID --location us-east4

Copy the printed ``VERTEX_AGENT_ENGINE_ID`` into ``terraform/terraform.tfvars``
(or your local ``.env``) to enable persistent ``VertexAiSessionService`` and
``VertexAiMemoryBankService``.
"""

from __future__ import annotations

import argparse

import vertexai


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision Vertex AI Agent Engine for Memory Bank.")
    parser.add_argument("--project", required=True, help="GCP project ID.")
    parser.add_argument("--location", default="us-east4", help="GCP region (default: us-east4).")
    parser.add_argument(
        "--display-name",
        default="clubhouse-concierge-memory",
        help="Display name for the Agent Engine resource.",
    )
    args = parser.parse_args()

    client = vertexai.Client(project=args.project, location=args.location)
    agent_engine = client.agent_engines.create(
        config={"display_name": args.display_name}
    )
    resource_name = agent_engine.api_resource.name
    engine_id = resource_name.rstrip("/").split("/")[-1]
    print(f"Created Agent Engine: {resource_name}")
    print(f"VERTEX_AGENT_ENGINE_ID={engine_id}")


if __name__ == "__main__":
    main()
