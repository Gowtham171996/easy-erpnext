#!/bin/bash

# Define names for our resources.
NETWORK_NAME="solventum-traefik-network"
POD_NAME="traefik-pod"
TRAEFIK_CONTAINER_NAME="traefik"
PORTFOLIO_APP_NAME="gowthamportfolio-app"

# --- Step 1: Cleanup any previous runs ---
# This makes the script idempotent and prevents "already exists" errors.
echo "Cleaning up any old Podman resources..."
sudo podman rm -f $PORTFOLIO_APP_NAME
sudo podman rm -f $TRAEFIK_CONTAINER_NAME
sudo podman pod rm -f $POD_NAME
sudo podman network rm $NETWORK_NAME

# --- Step 2: Create a Podman network ---
echo "Creating Podman network: $NETWORK_NAME"
sudo podman network create $NETWORK_NAME

# --- Step 3: Create a Podman pod ---
# A pod is a group of containers that share resources like network and storage.
# We'll host both Traefik and your portfolio app in this pod.
echo "Creating Podman pod: $POD_NAME"
sudo podman pod create \
  --name $POD_NAME \
  -p 80:80 \
  -p 443:443 \
  --network $NETWORK_NAME

# --- Step 4: Create named volume for Traefik data ---
echo "Creating volume for Traefik ACME data..."
sudo podman volume create traefik-acme-volume

# --- Step 5: Run Traefik container ---
echo "Starting Traefik container..."
sudo podman run -d --replace \
  --pod $POD_NAME \
  --name $TRAEFIK_CONTAINER_NAME \
  -v traefik-acme-volume:/traefik.acme.json \
  --label "traefik.enable=true" \
  --label "traefik.http.routers.dashboard.rule=Host(\`traefik.solventumrnd.com\`)" \
  --label traefik.http.routers.dashboard.entrypoints=websecure \
  --label traefik.http.routers.dashboard.service=api@internal \
  --label traefik.http.routers.dashboard.tls.certresolver=letsencrypt \
  --label "traefik.http.middlewares.https-redirect.redirectscheme.scheme=https" \
  docker.io/library/traefik:v3.0 \
  --providers.docker=true \
  --api.dashboard=true \
  --entrypoints.web.address=:80 \
  --entrypoints.websecure.address=:443 \
  --certificatesresolvers.letsencrypt.acme.email=hello@solventumrnd.com \
  --certificatesresolvers.letsencrypt.acme.storage=/traefik.acme.json \
  --certificatesresolvers.letsencrypt.acme.httpchallenge.entrypoint=web

# --- Step 6: Wait for Traefik to be ready ---
echo "Waiting for Traefik to initialize... (20 seconds)"
sleep 20

# --- Step 7: Run the portfolio app container ---
echo "Starting portfolio app container..."
sudo podman run -d --replace \
  --pod $POD_NAME \
  --name $PORTFOLIO_APP_NAME \
  --label "traefik.enable=true" \
  --label "traefik.http.routers.portfolio.rule=Host(\`portfolio.solventumrnd.com\`)" \
  --label "traefik.http.routers.portfolio.entrypoints=websecure" \
  --label "traefik.http.routers.portfolio.tls.certresolver=letsencrypt" \
  --label traefik.http.services.portfolio-service.loadbalancer.server.port=8501 \
  --label traefik.http.routers.portfolio.tls.certresolver=letsencrypt \
  docker.io/gowthambc/portfolio-streamlit-app:latest

# --- Step 8: Verification ---
echo "Setup complete. Verifying status..."
echo "--- Pod status ---"
sudo podman pod ps
echo "--- Traefik container status ---"
sudo podman ps -a --filter name=$TRAEFIK_CONTAINER_NAME
echo "--- Portfolio app container status ---"
sudo podman ps -a --filter name=$PORTFOLIO_APP_NAME
echo "Traefik dashboard should be available at https://traefik.solventumrnd.com/"
echo "Your portfolio app should be available at https://portfolio.solventumrnd.com/"