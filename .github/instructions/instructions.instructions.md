---
applyTo: '**'
---
The goal is to have
1. Traefik at port 80 and 443 (if https it should go through traefik only so no https possible by erpnext, that is the reason we are writing traefik dynamic configuration file)
2. ERPNext HTTP 
   http://mysite.example.com:port (user defined port or default port) 
   ie. nginx (http) (default or user defined port) - backend 
   Good to have    
3. Erpnext HTTPS at port 443
   https://mysite.example.com   
   ie traefik 443 (https)  to nginx (http) - backend
   Main feature
   

When i say deploy to server
ssh ubuntu@122.166.196.81
cd Easyinstallerp 
python3 easy-install.py deploy --project=ecotraders --http-port=8086 --sitename='ecotraders.solventumrnd.com' --app=frappe --app=erpnext --no-ssl --no-traefik-labels

Buddy please dont touch maintainance docker. it has priority 1. so any docker we start up will have higher default priority than maintainance docker. so if maintainance docker is running and we start erpnext docker, erpnext docker will have higher priority than maintainance docker. so maintainance docker will be ignored by traefik.
