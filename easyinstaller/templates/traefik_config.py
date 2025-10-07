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
      service: "{service_name}"
      tls:
        certResolver: letsencrypt
      middlewares:
        - "proxy-render-fix"
        - "compress"

  services:
    {service_name}:
      loadBalancer:
        servers:
          - url: "http://backend:8000"
        passHostHeader: true
        healthCheck:
          path: "/app"
          interval: "10s"
          timeout: "5s"

  middlewares:
    proxy-render-fix:
      headers:
        customRequestHeaders:
          X-Forwarded-Proto: "https"
          Host: "{sitename}"
        customResponseHeaders:
          Access-Control-Allow-Origin: "*"
    compress:
      compress: {}