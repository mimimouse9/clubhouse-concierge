# Step-by-Step GCP Deployment Guide (`us-east4`)

This guide deploys **Clubhouse Concierge** live to a **personal Google Cloud project** in **`us-east4` (Northern Virginia)** — which has General Availability (GA) support for Cloud Run, Firestore, Artifact Registry, Secret Manager, Cloud DLP, Cloud Trace, Gemini 3.x, and Vertex AI Agent Engine (Sessions & Memory Bank).

> **Tip:** Run these steps in **Google Cloud Shell** (click the `>_` icon at the top-right of [console.cloud.google.com](https://console.cloud.google.com)). Cloud Shell already has `gcloud`, `terraform`, `python3`, and `git` pre-installed — zero local installation required!

---

## Prerequisites
1. A **personal** Google Cloud account with billing enabled (do not use a corporate or customer production project).
2. A **public GitHub repository** containing this code pushed at the repository root.

---

## Step 1 — Create or Select Your GCP Project

In Cloud Shell:

```bash
export PROJECT_ID="clubhouse-concierge-yourname"   # pick a globally unique lowercase ID
export REGION="us-east4"

# Option A: Create a brand-new project (skip if you already created one in Console)
gcloud projects create "$PROJECT_ID" --name="Clubhouse Concierge"

# Set as active project
gcloud config set project "$PROJECT_ID"
gcloud config set compute/region "$REGION"
```

If you created a new project, link a billing account in the [GCP Billing Console](https://console.cloud.google.com/billing) before continuing.

---

## Step 2 — Clone Your Repository

```bash
git clone https://github.com/YOUR_GITHUB_USER/clubhouse-concierge.git
cd clubhouse-concierge
```

---

## Step 3 — Enable Core APIs & Bootstrap Artifact Registry

Enable the APIs required to build the image and provision resources:

```bash
gcloud services enable \
  aiplatform.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  cloudtrace.googleapis.com \
  dlp.googleapis.com \
  firestore.googleapis.com \
  iam.googleapis.com \
  logging.googleapis.com \
  run.googleapis.com \
  secretmanager.googleapis.com
```

Create the Artifact Registry repo so Cloud Build can push the first image:

```bash
gcloud artifacts repositories create clubhouse-concierge \
  --repository-format=docker \
  --location="$REGION" \
  --description="Clubhouse Concierge container images"
```

---

## Step 4 — Build and Push the Container Image (via Cloud Build)

This builds both the React + Vite frontend and the Python ADK + FastAPI backend in the cloud (no local Docker required):

```bash
export IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/clubhouse-concierge/app:v1"

gcloud builds submit --tag "$IMAGE_URI" .
```

Wait 2–4 minutes until Cloud Build reports `SUCCESS`.

---

## Step 5 — Provision Vertex AI Agent Engine (Managed Sessions & Memory Bank)

This gives your agent persistent `VertexAiSessionService` and `VertexAiMemoryBankService` in `us-east4`:

```bash
python3 -m pip install --user google-cloud-aiplatform
python3 scripts/create_agent_engine.py --project "$PROJECT_ID" --location "$REGION"
```

Copy the printed ID, e.g.:
```bash
export AGENT_ENGINE_ID="1234567890123456789"
```

*(If you want to skip Memory Bank for now and test quickly, leave `AGENT_ENGINE_ID=""` — the app will automatically fall back to in-memory ADK sessions while still persisting saved courses, holds, and profiles in Firestore.)*

---

## Step 6 — Deploy Infrastructure with Terraform

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
```

Populate `terraform.tfvars` (this file is **gitignored** — never commit it):

```bash
cat <<EOF > terraform.tfvars
project_id             = "${PROJECT_ID}"
region                 = "${REGION}"
firestore_location     = "${REGION}"
service_name           = "clubhouse-concierge"
image_uri              = "${IMAGE_URI}"
vertex_agent_engine_id = "${AGENT_ENGINE_ID}"
enable_cloud_dlp       = true
enable_cloud_trace     = true
allow_unauthenticated  = true
EOF
```

Initialize, import the Artifact Registry repo created in Step 3 (and existing `(default)` Firestore DB if your project already has one), preview, and apply:

```bash
terraform init
terraform import google_artifact_registry_repository.app_repo "projects/${PROJECT_ID}/locations/${REGION}/repositories/clubhouse-concierge"
terraform plan -out=tfplan
terraform apply tfplan
```

Terraform outputs your live HTTPS URL:
```
cloud_run_url = "https://clubhouse-concierge-xxxxxxxxxx-uk.a.run.app"
```

*(Because the service authenticates to Vertex AI via its dedicated least-privilege service account and ADC, you do **not** need to store a static Gemini API key. If you ever switch `GOOGLE_GENAI_USE_VERTEXAI=FALSE`, add your key to Secret Manager with `echo -n "YOUR_KEY" | gcloud secrets versions add clubhouse-gemini-api-key --data-file=-`.)*

---

## Step 7 — Verify the Live Deployment

```bash
CLOUD_RUN_URL="$(terraform output -raw cloud_run_url)"
curl -s "${CLOUD_RUN_URL}/api/health" | python3 -m json.tool
```

Confirm `"status": "ok"`, `"region": "us-east4"`, `"storage_backend": "firestore"`, `"cloud_dlp_enabled": true`, and `"cloud_trace_enabled": true`.

Open `${CLOUD_RUN_URL}` in your browser, try preparing a dossier (for example, *Old Course at St Andrews*), open the **Trace** drawer to confirm sub-agent routing, and view traces in **Cloud Console → Trace → Trace Explorer** and JSON logs in **Cloud Console → Logging → Logs Explorer**.

---

## Optional — Updating After Code Changes

```bash
cd ~/clubhouse-concierge
git pull
export IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/clubhouse-concierge/app:v2"
gcloud builds submit --tag "$IMAGE_URI" .
cd terraform
sed -i "s|image_uri.*|image_uri = \"${IMAGE_URI}\"|" terraform.tfvars
terraform apply -auto-approve
```

## Optional — Clean Up / Avoid Ongoing Costs

Cloud Run scales to zero (`min_instance_count = 0`) and Firestore has a generous free tier. To tear everything down:

```bash
cd ~/clubhouse-concierge/terraform
terraform destroy
```
