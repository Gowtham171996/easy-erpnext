# ecotraders Traefik configuration changes (server-side)

Date: 2025-10-11
Server: ubuntu@122.166.196.81

This file documents the manual changes performed on the server to make
https://ecotraders.solventumrnd.com render correctly through Traefik.

Purpose
-------
- Record which files were edited on the server and what commands were run.
- Provide exact paths and a small rollback guide so you can re-run or revert
  the same changes after a fresh git pull.

Files touched
-------------
- /home/ubuntu/docker/traefik-dynamic/ecotraders-dynamic.yaml
  - Backup created at: /home/ubuntu/docker/traefik-dynamic/ecotraders-dynamic.yaml.bak

Commands executed (summary)
---------------------------
1. Connect Traefik to the ecotraders compose network so it can resolve container names:

   docker network connect ecotraders_default traefik

2. Back up and edit the file-provider dynamic file used by Traefik:

   cp /home/ubuntu/docker/traefik-dynamic/ecotraders-dynamic.yaml \
      /home/ubuntu/docker/traefik-dynamic/ecotraders-dynamic.yaml.bak

   # Edit the dynamic file (the changes are described below). After saving, trigger a reload:
   touch /home/ubuntu/docker/traefik-dynamic/ecotraders-dynamic.yaml

3. Inspect Traefik logs to confirm the file provider reload and combined configuration:

   docker logs traefik --tail 200

4. Quick functional checks performed from the server:

   # Request via Traefik (HTTPS)
   curl -sk -D - https://ecotraders.solventumrnd.com/ --max-time 10

   # Direct to frontend container (HTTP) using Host header to emulate Traefik forwarding
   curl -sS -D - http://172.20.0.10:8080/ -H 'Host: ecotraders.solventumrnd.com' --max-time 10

What I changed in the dynamic file
---------------------------------
- Router targets: changed the service target from backend:8000 to frontend:8080 so Traefik routes to the
  frontend container which serves the UI and assets.

- Added passHostHeader: true under the service loadBalancer so the backend receives the Host header.

- Set explicit router priority to prefer the file-provider router:
  - added `priority: 100` to `ecotraders-router-https` and `ecotraders-router-http`.

- Middleware: ensured a middleware `proxy-render-fix` exists and sets the request header
  X-Forwarded-Proto: "https" so the web app generates HTTPS asset links.

Why this fixed the rendering problem
-----------------------------------
- Traefik was previously routing the hostname to an unrelated maintenance container
  (docker provider router `ecotraders-maintenance`) which returned the Boa/maintenance 302.
  By pointing the file-provider router to the real `frontend:8080` and ensuring headers
  (Host + X-Forwarded-Proto) are passed, the frontend returns the correct HTML with
  relative /assets/ links and resources load correctly when accessed via Traefik.

Rollback instructions
---------------------
If you need to revert to the original dynamic config, run:

  cp /home/ubuntu/docker/traefik-dynamic/ecotraders-dynamic.yaml.bak \
     /home/ubuntu/docker/traefik-dynamic/ecotraders-dynamic.yaml
  touch /home/ubuntu/docker/traefik-dynamic/ecotraders-dynamic.yaml

To disconnect Traefik from the project network (not usually required):

  docker network disconnect ecotraders_default traefik || true

Notes & follow-ups
------------------
- The Docker provider still shows a router named `ecotraders-maintenance` (priority 1)
  which matches the Host. Ideally you should remove or rename that container/router or
  remove its Traefik labels so there is no collision in the future.

- The dynamic file location used by Traefik is: `/home/ubuntu/docker/traefik-dynamic/`.
  If you update files there, trigger a reload by `touch`ing the file as shown above.

- If you want this change to be persistent across deploys by `easy-install.py`, ensure the
  deploy tool generates the same file (the script was updated in the repo to emit the
  frontend:8080 target in the template). This markdown is the server-side record.

Contact
-------
If anything looks off after you `git pull` and re-run the creation/deploy, open an issue
or ping me with the output of `docker logs traefik --tail 200` and `docker ps --format '{{.Names}}\t{{.Ports}}'`.
