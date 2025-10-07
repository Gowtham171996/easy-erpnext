---
applyTo: '**'
---
The goal is to have
1. Traefik at port 80 and 443 (if https it should go through traefik only so no https possible by erpnext, that is the reason we are writing traefik dynamic configuration file)
2. ERPNext at userdefined port 8086 http://mysite.example.com:8086 DONT NEED IT
3. Erpnext at port 443 https://mysite.example.com  WE SHALL USE THIS ONLY


When i say deploy to server
ssh ubuntu@122.166.196.81
cd Easyinstallerp 
python3 easy-install.py deploy --project=ecotraders --http-port=8086 --sitename='ecotraders.solventumrnd.com' --app=frappe --app=erpnext --no-ssl --no-traefik-labels

