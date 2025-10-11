#!/bin/bash

# Define names for our resources.
NETWORK_NAME="solventum-traefik-network"
POD_NAME="traefik-pod"
TRAEFIK_CONTAINER_NAME="traefik"
MAINTENANCE_APP_NAME="maintenance-page"

echo " Verifying status..."
echo "--- Pod status ---"
sudo podman pod ps
echo "--- Traefik container status ---"
sudo podman ps -a --filter name=$TRAEFIK_CONTAINER_NAME

# --- Step 7: Run the maintenance app container ---
echo "Running the maintenance app container..."
sudo podman run -d --replace \
  --name $MAINTENANCE_APP_NAME \
  --pod $POD_NAME \
  -e TEAM_NAME="Team Solventum" \
  -e TITLE="Under Development" \
  -e MAIL_ADDRESS="hello@solventumrnd.com" \
  -e LINK_COLOR="#dc8100" \
  -e THEME="Light" \
  -e PORT=8080 \
  -e RESPONSE_CODE="503 Service Unavailable" \
  -e MESSAGE="This service is currently undergoing development. {{contact}} now at hello@solventumrnd.com or +91 9538027519 Whatsapp only" \
  -e CONTACT_LINK="contact us" \
  --label traefik.enable=true \
  --label "traefik.http.routers.maintenance.rule=Host(\`ecotraders.solventumrnd.com\`) || Host(\`fxp-ems.com\`) || Host(\`erp.fxp-ems.com\`) || Host(\`portfolio.solventumrnd.com\`)" \
  --label traefik.http.routers.maintenance.priority=1 \
  --label traefik.http.routers.maintenance.entrypoints=websecure \
  --label traefik.http.routers.maintenance.tls.certresolver=letsencrypt \
  --label traefik.http.services.maintenance.loadbalancer.server.port=8080 \
  \
  docker.io/wickerlabs/maintenance:latest

# --- Step 8: Verification ---
echo "Setup complete. Verifying status..."
echo "--- Maintenance app container status ---"
sudo podman ps -a --filter name=$MAINTENANCE_APP_NAME
echo "Traefik dashboard should be available at https://traefik.solventumrnd.com/"
echo "Your maintenance app should be available at https://ecotraders.solventumrnd.com/, https://fxp-ems.com/ and https://erp.fxp-ems.com/"