def generate_traefik_dynamic_config(project: str, sitename: str):
    """Generate Traefik dynamic configuration file."""
    router_name = f"{project}-router"
    service_name = f"{project}-service"

    content = f"""# Dynamic configuration
http:
  routers:
    {router_name}-https:
      entryPoints:
        - "websecure"
      rule: "Host(`{sitename}`)"
      service: "frontend"
      tls:
        certResolver: letsencrypt
      middlewares:
        - "secure-headers"
        - "proxy-headers"

  services:
    frontend:
      loadBalancer:
        servers:
          - url: "http://frontend:8080"
        passHostHeader: true
        healthCheck:
          path: "/"
          interval: "10s"
          timeout: "3s"

  middlewares:
    secure-headers:
      headers:
        sslRedirect: true
        forceSTSHeader: true
        stsIncludeSubdomains: true
        stsPreload: true
        stsSeconds: 31536000
    proxy-headers:
      headers:
        customRequestHeaders:
          X-Forwarded-Proto: "https"
          X-Forwarded-For: true
          X-Real-IP: true
        customResponseHeaders:
          Strict-Transport-Security: "max-age=31536000"