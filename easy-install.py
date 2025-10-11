#!/usr/bin/env python3

import argparse
import base64
import logging
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
import requests
from urllib3.exceptions import InsecureRequestWarning
import urllib3

# Suppress only the single InsecureRequestWarning from urllib3
urllib3.disable_warnings(InsecureRequestWarning)
from shutil import move, unpack_archive, which
from typing import Dict, List

# --- Configuration and Logging ---
logging.basicConfig(
    filename="easy-install.log",
    filemode="w",
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

# --- Global Constants ---
# Path where the external Traefik instance should read dynamic configuration files
TRAEFIK_DYNAMIC_PATH = "/home/ubuntu/docker/traefik-dynamic"


def cprint(*args, level: int = 1):
    """
    logs colorful messages
    level = 1 : RED (Errors/Critical)
    level = 2 : GREEN (Success/Confirmation)
    level = 3 : YELLOW (Warnings/Information)

    default level = 1
    """
    CRED = "\033[31m"
    CGRN = "\33[92m"
    CYLW = "\033[93m"
    reset = "\033[0m"
    message = " ".join(map(str, args))
    if level == 1:
        print(CRED, message, reset)
        logging.error(message)
    if level == 2:
        print(CGRN, message, reset)
        logging.info(message)
    if level == 3:
        print(CYLW, message, reset)
        logging.warning(message)


# --- Docker Repository Management ---
def clone_frappe_docker_repo() -> None:
    try:
        urllib.request.urlretrieve(
            "https://github.com/frappe/frappe_docker/archive/refs/heads/main.zip",
            "frappe_docker.zip",
        )
        logging.info("Downloaded frappe_docker zip file from GitHub")
        unpack_archive("frappe_docker.zip", ".")
        # Unzipping the frappe_docker.zip creates a folder "frappe_docker-main"
        move("frappe_docker-main", "frappe_docker")
        logging.info("Unzipped and Renamed frappe_docker")
        os.remove("frappe_docker.zip")
        cprint("Cloned frappe_docker repository.", level=2)
    except Exception as e:
        logging.error("Download and unzip failed", exc_info=True)
        cprint("\nCloning frappe_docker Failed\n\n", "[ERROR]: ", e, level=1)


def get_frappe_docker_path():
    return os.path.join(os.getcwd(), "frappe_docker")


def check_repo_exists() -> bool:
    return os.path.exists(get_frappe_docker_path())


# --- Environment Variable Handling ---
def get_from_env(dir, file) -> Dict:
    env_vars = {}
    # Handle case where file might not exist yet when checking example.env
    if not os.path.exists(os.path.join(dir, file)):
        return {}

    with open(os.path.join(dir, file)) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            key, value = line.strip().split("=", 1)
            env_vars[key] = value
    return env_vars


def write_to_env(
    frappe_docker_dir: str,
    out_file: str,
    sites: List[str],
    db_pass: str,
    admin_pass: str,
    email: str,
    cronstring: str,
    erpnext_version: str = None,
    http_port: str = None,
    custom_image: str = None,
    custom_tag: str = None,
) -> None:
    # Quoting sites is necessary for multi-site setups in the .env file
    quoted_sites = ",".join([f"`{site}`" for site in sites]).strip(",")

    # Safely get ERPNEXT_VERSION from example.env if not provided
    example_env = get_from_env(frappe_docker_dir, "example.env")
    erpnext_version = erpnext_version or example_env.get("ERPNEXT_VERSION", "latest")

    env_file_lines = [
        # defaults to latest version of ERPNext
        f"ERPNEXT_VERSION={erpnext_version}\n",
        f"DB_PASSWORD={db_pass}\n",
        "DB_HOST=db\n",
        "DB_PORT=3306\n",
        "REDIS_CACHE=redis-cache:6379\n",
        "REDIS_QUEUE=redis-queue:6379\n",
        "REDIS_SOCKETIO=redis-socketio:6379\n",
        f"LETSENCRYPT_EMAIL={email}\n",
        f"SITE_ADMIN_PASS={admin_pass}\n",
        f"SITES={quoted_sites}\n",
        "PULL_POLICY=missing\n",
        f'BACKUP_CRONSTRING="{cronstring}"\n',
    ]

    if http_port:
        # Note: This is HTTP_PUBLISH_PORT which only affects non-Traefik setups (traefik-proxy.yaml)
        env_file_lines.append(f"HTTP_PUBLISH_PORT={http_port}\n")

    if custom_image:
        env_file_lines.append(f"CUSTOM_IMAGE={custom_image}\n")

    if custom_tag:
        env_file_lines.append(f"CUSTOM_TAG={custom_tag}\n")

    with open(os.path.join(out_file), "w") as f:
        f.writelines(env_file_lines)


def generate_pass(length: int = 12) -> str:
    """Generate random hash using best available randomness source."""
    import math
    import secrets

    if not length:
        length = 56

    return secrets.token_hex(math.ceil(length / 2))[:length]


# --- Docker Runtime Installation ---
def install_docker():
    cprint("Docker is not installed, Installing Docker...", level=3)
    logging.info("Docker not found, installing Docker")
    if platform.system() == "Darwin" or platform.system() == "Windows":
        cprint(
            f"""
            This script doesn't install Docker on {"Mac" if platform.system()=="Darwin" else "Windows"}.

            Please go through the Docker Installation docs for your system and run this script again""")
        logging.debug("Docker setup failed due to platform is not Linux")
        sys.exit(1)
    try:
        # Download and execute the official Docker installation script
        ps = subprocess.run(
            ["curl", "-fsSL", "https://get.docker.com"],
            capture_output=True,
            check=True,
        )
        subprocess.run(["/bin/bash"], input=ps.stdout, capture_output=True)
        # Add user to the docker group
        subprocess.run(
            [
                "sudo",
                "usermod",
                "-aG",
                "docker",
                str(os.getenv("USER")),
            ],
            check=True,
        )
        cprint("Waiting Docker to start", level=3)
        time.sleep(10)
        # Restart docker service
        subprocess.run(
            [
                "sudo",
                "systemctl",
                "restart",
                "docker.service",
            ],
            check=True,
        )
    except Exception as e:
        logging.error("Installing Docker failed", exc_info=True)
        cprint("Failed to Install Docker\n", e)
        cprint("\n Try Installing Docker Manually and re-run this script again\n")
        sys.exit(1)


def install_container_runtime(runtime="docker"):
    if which(runtime) is not None:
        cprint(runtime.title() + " is already installed", level=2)
        return
    if runtime == "docker":
        install_docker()


# --- Traefik Dynamic Config Generation ---
def generate_traefik_dynamic_config(project: str, sitename: str):
    """
    Generates the Traefik dynamic YAML configuration file for an external file provider.
    This configures access for both HTTPS (websecure) and HTTP (web, typically 80 or 8080).
    """

    router_name = f"{project}-router"
    service_name = f"{project}-service"
# Remove extra indentation before content so function compiles
    content = f"""# {TRAEFIK_DYNAMIC_PATH}/{project}-dynamic.yaml
# DYNAMICALLY GENERATED by easy-install.py - Traefik Dynamic File Provider Config
http:
    routers:
        # 1. HTTPS Router (Secure Access on 443/websecure)
        {router_name}-https:
            # give file-provider router a higher priority than maintenance docker routers
            priority: 100
            entryPoints:
                - "websecure"
            rule: "Host(`{sitename}`)"
            service: {service_name}
            # Configuring TLS and CertResolver for mandatory HTTPS
            tls:
                certResolver: letsencrypt
            # Applying the required security and proxy middlewares
            middlewares:
                - "proxy-render-fix"
                - "security-headers-middleware@docker"

        # 2. HTTP Router (Non-secure Access on 80/web)
        {router_name}-http:
            priority: 100
            entryPoints:
                - "web" # Assumed to be externally configured for port 80 or 8080
            rule: "Host(`{sitename}`)"
            service: {service_name}

    services:
        {service_name}:
            loadBalancer:
                # Ensure Host header is forwarded to backend so Frappe generates correct links
                passHostHeader: true
                # Target the ERPNext frontend (serves static assets) instead of backend:8000
                servers:
                    - url: "http://frontend:8080"

    middlewares:
        # Middleware to fix application rendering issues when behind an HTTPS proxy
        proxy-render-fix:
            headers:
                # Ensures Frappe/ERPNext generates correct HTTPS links internally
                customRequestHeaders:
                    X-Forwarded-Proto: "https"
"""

    dynamic_config_path = os.path.join(TRAEFIK_DYNAMIC_PATH, f"{project}-dynamic.yaml")

    os.makedirs(os.path.dirname(dynamic_config_path), exist_ok=True)

    with open(dynamic_config_path, "w") as f:
        f.write(content)
        logging.info(f"Generated Traefik dynamic config at {dynamic_config_path}")
        cprint(f"Generated Traefik dynamic config at: {dynamic_config_path} for dual HTTP/HTTPS access.", level=2)


def generate_full_backup_override(
    erpnext_version: str,
    cronstring: str,
    host_path: str,
    custom_image: str = None,
    custom_tag: str = None
):
    """
    Dynamically generates compose.backup.yaml to fully define the backup service,
    including image, volumes, and cron command.
    """

    # 1. Determine the image to use for the backup service (same as backend/worker)
    if custom_image and custom_tag:
        image_name = f"{custom_image}:{custom_tag}"
    elif erpnext_version:
        image_name = f"frappe/erpnext:{erpnext_version}"
    else:
        # Fallback to the default from example.env if version is somehow missing
        example_env = get_from_env(get_frappe_docker_path(), "example.env")
        image_name = f"frappe/erpnext:{example_env.get('ERPNEXT_VERSION', 'latest')}"

    # 2. Define the content of the full backup override
    content = f"""# frappe_docker/overrides/compose.backup.yaml
# DYNAMICALLY GENERATED by easy-install.py - Fully defines backup service
services:
  backup:
    image: {image_name}
    restart: always
    depends_on:
      - db
    # Set the command to run the cron job using the configured schedule
    command: sh -c "echo '{cronstring} /usr/local/bin/backup' | crontab - && crond -f"
    environment:
      # This is set in the environment file but useful for documentation
      - BACKUP_CRONSTRING=${{BACKUP_CRONSTRING}}
    volumes:
      # 1. Mount the host backup path (e.g., /home/ubuntu/backup/erpdata)
      - {host_path}:/backups
      # 2. Mount sites data volume (referenced here)
      - sites-vol:/home/frappe/frappe-bench/sites

volumes:
  sites-vol:
    # Explicit definition of the volume
"""

    frappe_docker_path = get_frappe_docker_path()
    backup_override_path = os.path.join(frappe_docker_path, "overrides", "compose.backup.yaml")

    os.makedirs(os.path.dirname(backup_override_path), exist_ok=True)

    with open(backup_override_path, "w") as f:
        f.write(content)


# --- Production Management Functions ---
def start_prod(
    project: str,
    sites: List[str] = [],
    email: str = None,
    cronstring: str = None,
    version: str = None,
    image: str = None,
    apps: List[str] = [],
    is_https: bool = True,
    http_port: str = None, # Port is now consistently handled as a string
    is_traefik_labels: bool = True,
    host_backup_path: str = None,
):
    if not check_repo_exists():
        clone_frappe_docker_repo()
    install_container_runtime()

    frappe_docker_dir = get_frappe_docker_path()
    env_file_name = f"{project}.env"

    # --- 1. Determine the Output Directory for Config Files ---
    primary_sitename = sites[0].replace("`", "") if sites else f"{project}.localhost"

    # Use the first site name for the specific config output directory
    output_dir = os.path.join(host_backup_path, primary_sitename)
    os.makedirs(output_dir, exist_ok=True) # Ensure this specific output directory exists
    cprint(f"Configuration files will be stored in: {output_dir}", level=3)

    env_file_dir = output_dir
    env_file_path = os.path.join(output_dir, env_file_name)
    compose_file_name = os.path.join(output_dir, f"{project}-compose.yml")
    passwords_file_path = os.path.join(output_dir, f"{project}-passwords.txt")


    # Variables that might be read from or written to the .env file
    admin_pass = ""
    db_pass = ""
    custom_image = None
    custom_tag = None
    erpnext_version = version # Use CLI version as starting point

    if image:
        custom_image = image
        custom_tag = version

    # Check if .env file already exists to reuse passwords
    if not os.path.exists(env_file_path):
        admin_pass = generate_pass()
        db_pass = generate_pass(9)

        # Load default version if not provided via CLI
        example_env = get_from_env(frappe_docker_dir, "example.env")
        erpnext_version = erpnext_version or example_env.get("ERPNEXT_VERSION", "latest")

        write_to_env(
            frappe_docker_dir=frappe_docker_dir,
            out_file=env_file_path,
            sites=sites,
            db_pass=db_pass,
            admin_pass=admin_pass,
            email=email,
            cronstring=cronstring,
            erpnext_version=erpnext_version,
            # Always set HTTP_PUBLISH_PORT when user provided an explicit http_port.
            # Some compose templates reference this variable even when Traefik labels
            # are present (for published host ports). Writing it ensures the generated
            # compose reflects the user's requested host port.
            http_port=http_port if http_port else None,
            custom_image=custom_image,
            custom_tag=custom_tag,
        )
        cprint(f"Generated new environment file at: {env_file_path}", level=2)

        # Store passwords for initial use
        with open(
            passwords_file_path, "w"
        ) as en:
            en.writelines(f"ADMINISTRATOR_PASSWORD={admin_pass}\n")
            en.writelines(f"MARIADB_ROOT_PASSWORD={db_pass}\n")
        cprint(f"Generated passwords file at: {passwords_file_path}", level=2)

        cprint(
            "\nA .env file is generated with basic configs. Please edit it to fit to your needs \n",
            level=3,
        )
    else:
        cprint(f"Loaded existing environment file from: {env_file_path}", level=2)
        # Load existing env vars
        env = get_from_env(env_file_dir, env_file_name)
        # Ensure 'sites' uses the content from the env file if available
        sites_from_env = env["SITES"].replace("`", "").split(",") if env.get("SITES") else []
        if sites_from_env:
            sites = sites_from_env # Prefer existing sites from env file

        db_pass = env.get("DB_PASSWORD")
        admin_pass = env.get("SITE_ADMIN_PASS")
        email = env.get("LETSENCRYPT_EMAIL")
        cronstring = env.get("BACKUP_CRONSTRING", cronstring).strip('"') # Read existing cronstring
        custom_image = env.get("CUSTOM_IMAGE")
        custom_tag = env.get("CUSTOM_TAG")

        # Use existing version if CLI didn't provide one
        erpnext_version = version or env.get("ERPNEXT_VERSION")

        # Rewrite the env file to update non-persistent vars like version/image/cronstring
        write_to_env(
            frappe_docker_dir=frappe_docker_dir,
            out_file=env_file_path,
            sites=sites,
            db_pass=db_pass,
            admin_pass=admin_pass,
            email=email,
            cronstring=cronstring,
            erpnext_version=erpnext_version,
            # Always set HTTP_PUBLISH_PORT when user provided an explicit http_port.
            http_port=http_port if http_port else None,
            custom_image=custom_image,
            custom_tag=custom_tag,
        )
        cprint(f"Updated environment file content at: {env_file_path}", level=2)


    # --- Override File Generation ---
    if is_traefik_labels and sites:
        primary_sitename = sites[0].replace("`", "")

        # Generate the host-side Traefik dynamic configuration file
        generate_traefik_dynamic_config(
            project=project,
            sitename=primary_sitename,
        )

    # Generate the full, self-contained backup service definition
    if host_backup_path and erpnext_version and cronstring:

        # 1. Create the base host directory
        os.makedirs(host_backup_path, exist_ok=True)
        cprint(f"Created base host backup directory: {host_backup_path}", level=2)

        # 2. Explicitly create site-specific subdirectories on the host.
        if sites:
            sanitized_sites = [s.strip("`") for s in sites]
            for site in sanitized_sites:
                site_backup_path = os.path.join(host_backup_path, site)
                os.makedirs(site_backup_path, exist_ok=True)
                cprint(f"Created site-specific backup path: {site_backup_path}", level=2)

        generate_full_backup_override(
            erpnext_version=erpnext_version,
            cronstring=cronstring,
            host_path=host_backup_path,
            custom_image=custom_image,
            custom_tag=custom_tag
        )
        backup_override_path = os.path.join(frappe_docker_dir, "overrides", "compose.backup.yaml")
        cprint(f"Generated dynamic Docker Compose backup override at: {backup_override_path}", level=2)

    # --- End Override File Generation ---

    cprint(
        f"\nPlease refer to {env_file_path} to know which keys to set\n\n",
        level=3,
    )

    # Generate the final docker-compose.yml file from overrides
    try:
        command = [
            "docker",
            "compose",
            "--project-name",
            project,
            # CRITICAL FIX: We must include the base compose.yaml as it defines most volumes/networks
            "-f",
            "compose.yaml",

            "-f",
            "overrides/compose.mariadb.yaml",
            "-f",
            "overrides/compose.redis.yaml",
            "-f",
            (
                # Use compose.https.yaml if we are NOT using external Traefik
                "overrides/compose.https.yaml"
                if is_https and not is_traefik_labels
                else "overrides/compose.noproxy.yaml"
            ),
        ]

        # --- Conditional inclusion of Backup overrides ---
        if host_backup_path and erpnext_version and cronstring:
            # Use the dynamically generated, complete backup service definition
            command += [
                "-f",
                "overrides/compose.backup.yaml",
            ]
        else:
            # Fall back to the original static file if we couldn't generate the full one
            command += [
                "-f",
                "overrides/compose.backup-cron.yaml",
            ]


        command += [
            "--env-file",
            env_file_path,
            "config",
        ]

        with open(compose_file_name, "w") as f:
            subprocess.run(
                command,
                cwd=frappe_docker_dir,
                stdout=f,
                check=True,
            )
        cprint(f"Generated final Docker Compose file at: {compose_file_name}", level=2)

    except Exception:
        logging.error("Docker Compose generation failed", exc_info=True)
        cprint("\nGenerating Compose File failed\n")
        sys.exit(1)

    # Start the containers
    try:
        command = [
            "docker",
            "compose",
            "-p",
            project,
            "-f",
            compose_file_name,
            "up",
            "--force-recreate",
            "--remove-orphans",
            "-d",
        ]
        cprint(f"Starting Docker containers for project: {project}...", level=3)
        subprocess.run(
            command,
            check=True,
        )
        logging.info(f"Docker Compose file generated at {compose_file_name}")
        cprint(f"Containers for {project} started successfully.", level=2)

    except Exception as e:
        logging.error("Prod docker-compose failed", exc_info=True)
        cprint(" Docker Compose failed, please check the container logs\n", e)
        sys.exit(1)

    return db_pass, admin_pass, passwords_file_path


def verify_site_health(site_url: str, http_port: str = "8080", max_retries: int = 6, delay: int = 10) -> tuple[bool, str]:
    """
    Verify if the site is up and responding.
    Args:
        site_url: The site URL without protocol
        http_port: The HTTP port to check
        max_retries: Number of times to retry
        delay: Delay between retries in seconds
    Returns:
        Tuple of (success: bool, message: str)
    """
    urls = [
        f"http://{site_url}:{http_port}/api/method/frappe.auth.get_logged_user",  # HTTP check
        f"https://{site_url}/api/method/frappe.auth.get_logged_user"  # HTTPS check
    ]
    
    for attempt in range(max_retries):
        for url in urls:
            try:
                response = requests.get(url, timeout=5, verify=False)
                if response.status_code == 200:
                    return True, f"✅ Site is accessible at {url}"
                elif response.status_code == 401:  # Unauthorized but site is up
                    return True, f"✅ Site is running at {url} (requires login)"
            except requests.RequestException as e:
                logging.warning(f"Attempt {attempt + 1}/{max_retries} failed for {url}: {str(e)}")
        
        if attempt < max_retries - 1:  # Don't sleep on the last attempt
            time.sleep(delay)
    
    return False, "❌ Site is not accessible after multiple retries"

def take_site_backup(project: str, site_name: str) -> tuple[bool, str]:
    """
    Take a backup of the specified site using bench backup command
    Args:
        project: Docker project name
        site_name: Name of the site to backup
    Returns:
        Tuple of (success: bool, message: str)
    """
    try:
        cmd = [
            "docker", "compose",
            "-p", project,
            "exec", "-T", "backend",
            "bench", "--site", site_name,
            "execute", "frappe.utils.backups.backup"
        ]
        
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True
        )
        return True, "✅ Backup completed successfully"
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if e.stderr else str(e)
        return False, f"❌ Backup failed: {error_msg}"

def setup_prod(
    project: str,
    sites: List[str],
    email: str,
    cronstring: str,
    version: str = None,
    image: str = None,
    apps: List[str] = [],
    is_https: bool = False,
    http_port: str = None,
    is_traefik_labels: bool = True,
    host_backup_path: str = None,
) -> None:
    if len(sites) == 0:
        sites = ["site1.localhost"]

    db_pass, admin_pass, passwords_file_path = start_prod( # Capture the new passwords_file_path
        project=project,
        sites=sites,
        email=email,
        cronstring=cronstring,
        version=version,
        image=image,
        apps=apps,
        is_https=is_https,
        http_port=http_port,
        is_traefik_labels=is_traefik_labels,
        host_backup_path=host_backup_path,
    )

    # Create new sites after containers are up
    for sitename in sites:
        create_site(sitename, project, db_pass, admin_pass, apps)

    # FIX #3: Ensure the correct port is used in the final message.
    sitename_for_url = sites[0].strip("`")

    cprint(
        f"MariaDB root password is {db_pass}",
        level=2,
    )
    cprint(
        f"Site administrator password is {admin_pass}",
        level=2,
    )
    # Use the calculated path returned from start_prod for the final message
    cprint(f"Passwords are stored in {passwords_file_path}", level=3)

    if not is_https and http_port:
        # This uses the explicitly passed --http-port (8086)
        cprint(
            f"Access your Ecotraders site via HTTP at: http://{sitename_for_url}:{http_port}/app/home",
            level=2,
        )
    elif is_traefik_labels:
         # Inform the user about the Traefik setup (assuming it is externally listening on 443/8080)
         cprint(
            f"The site is configured for Traefik routing. Primary secure access: https://{sitename_for_url}",
            level=2,
        )
         cprint(
            f"Secondary non-secure access (if Traefik 'web' entrypoint is mapped to 8080): http://{sitename_for_url}:8080/login",
            level=2,
        )
    else:
        # Fallback for standard non-SSL deployment on default port
        cprint(
            f"Access your site via HTTP at: http://{sitename_for_url}:8080/app/home",
            level=2,
        )

    # Verify site health and take backup
    cprint("\nVerifying site accessibility and taking backup...", level=3)
    
    # Use the appropriate port based on configuration
    verify_port = http_port if not is_https and http_port else "8080"
    
    # Try to verify site health multiple times
    success, msg = verify_site_health(sitename_for_url, http_port=verify_port)
    cprint(f"Site Health Check: {msg}", level=2 if success else 1)
    
    if success:
        # If site is up, take backup
        backup_success, backup_msg = take_site_backup(project, sitename_for_url)
        cprint(f"Backup Status: {backup_msg}", level=2 if backup_success else 1)
    else:
        cprint("⚠️ Skipping backup as site is not accessible", level=3)


def update_prod(
    project: str,
    version: str = None,
    image: str = None,
    cronstring: str = None,
    is_https: bool = False,
    http_port: str = None,
    is_traefik_labels: bool = True,
    host_backup_path: str = None,
) -> None:
    # Start/Recreate containers with new image/version
    # We ignore the passwords_file_path on update
    db_pass, admin_pass, _ = start_prod(
        project=project,
        version=version,
        image=image,
        cronstring=cronstring,
        is_https=is_https,
        http_port=http_port,
        is_traefik_labels=is_traefik_labels,
        host_backup_path=host_backup_path,
    )

    # Migrate existing sites
    migrate_site(project=project)


def create_site(
    sitename: str,
    project: str,
    db_pass: str,
    admin_pass: str,
    apps: List[str] = [],
):
    apps = apps or []
    cprint(f"\nCreating site: {sitename} \n", level=3)

    # Build the bench new-site command
    command = [
        "docker",
        "compose",
        "-p",
        project,
        "exec",
        "backend",
        "bench",
        "new-site",
        "--no-mariadb-socket",
        f"--db-root-password={db_pass}",
        f"--admin-password={admin_pass}",
    ]

    for app in apps:
        command.append("--install-app")
        command.append(app)

    command.append(sitename)

    try:
        subprocess.run(
            command,
            check=True,
        )
        logging.info("New site creation completed")
        cprint(f"Site '{sitename}' created and apps installed successfully.", level=2)

        # FIX #1: Use the correct modern command 'enable-scheduler'
        cprint(f"Attempting to enable scheduler for site: {sitename}", level=3)
        scheduler_command = [
            "docker",
            "compose",
            "-p",
            project,
            "exec",
            "backend",
            "bench",
            "--site",
            sitename,
            "enable-scheduler" # Correct command for newer bench versions
        ]
        subprocess.run(scheduler_command, check=True)
        cprint(f"Scheduler successfully enabled for {sitename}.", level=2)

    except Exception as e:
        logging.error(f"Bench site creation or scheduler setup failed for {sitename}", exc_info=True)
        cprint(f"Bench Site creation or scheduler setup failed for {sitename}\n", e)


def migrate_site(project: str):
    cprint(f"\nMigrating sites for {project}", level=3)

    exec_command(
        project=project,
        command=[
            "bench",
            "--site",
            "all",
            "migrate",
        ],
    )


def exec_command(project: str, command: List[str] = [], interactive_terminal=False):
    if not command:
        command = ["echo", '"Please execute a command"']

    cprint(f"\nExecuting Command:\n{' '.join(command)}", level=3)
    exec_command = [
        "docker",
        "compose",
        "-p",
        project,
        "exec",
    ]

    if interactive_terminal:
        exec_command.append("-it")

    exec_command.append("backend")
    exec_command += command

    try:
        subprocess.run(
            exec_command,
            check=True,
        )
        logging.info("Exec command completed")
    except Exception as e:
        logging.error(f"Exec command failed for {project}", exc_info=True)
        cprint(f"Exec command failed for {project}\n", e)


def setup_dev_instance(project: str):
    if not check_repo_exists():
        clone_frappe_docker_repo()
    install_container_runtime()

    try:
        command = [
            "docker",
            "compose",
            "-f",
            "devcontainer-example/docker-compose.yml",
            "--project-name",
            project,
            "up",
            "-d",
        ]
        subprocess.run(
            command,
            cwd=get_frappe_docker_path(),
            check=True,
        )
        cprint(
            "Please go through the Development Documentation: https://github.com/frappe/frappe_docker/tree/main/docs/development.md to fully complete the setup.",
            level=2,
        )
        logging.info("Development Setup completed")
    except Exception as e:
        logging.error("Dev Environment setup failed", exc_info=True)
        cprint("Setting Up Development Environment Failed\n", e)


# --- Image Build Functions (Simplified for brevity, unchanged logic) ---
def build_image(
    push: bool,
    frappe_path: str,
    frappe_branch: str,
    containerfile_path: str,
    apps_json_path: str,
    tags: List[str],
    python_version: str,
    node_version: str,
):
    if not check_repo_exists():
        clone_frappe_docker_repo()
    install_container_runtime()

    if not tags:
        tags = ["custom-apps:latest"]

    apps_json_base64 = None
    try:
        with open(apps_json_path, "rb") as file_text:
            file_read = file_text.read()
            # Base64 encode the apps.json content for use in build args
            apps_json_base64 = (
                base64.encodebytes(file_read).decode("utf-8").replace("\n", "")
            )
    except Exception as e:
        logging.error("Unable to base64 encode apps.json", exc_info=True)
        cprint("\nUnable to base64 encode apps.json\n\n", "[ERROR]: ", e, level=1)
        sys.exit(1) # Added exit on error

    command = [
        which("docker"),
        "build",
        "--progress=plain",
    ]

    for tag in tags:
        command.append(f"--tag={tag}")

    command += [
        f"--file={containerfile_path}",
        f"--build-arg=FRAPPE_PATH={frappe_path}",
        f"--build-arg=FRAPPE_BRANCH={frappe_branch}",
        f"--build-arg=PYTHON_VERSION={python_version}",
        f"--build-arg=NODE_VERSION={node_version}",
        f"--build-arg=APPS_JSON_BASE64={apps_json_base64}",
        ".",
    ]

    try:
        subprocess.run(
            command,
            check=True,
            cwd="frappe_docker",
        )
    except Exception as e:
        logging.error("Image build failed", exc_info=True)
        cprint("\nImage build failed\n\n", "[ERROR]: ", e, level=1)
        sys.exit(1) # Added exit on error

    if push:
        try:
            for tag in tags:
                subprocess.run(
                    [which("docker"), "push", tag],
                    check=True,
                )
        except Exception as e:
            logging.error("Image push failed", exc_info=True)
            cprint("\nImage push failed\n\n", "[ERROR]: ", e, level=1)
            sys.exit(1) # Added exit on error


# --- Argument Parsing ---
def add_project_option(parser: argparse.ArgumentParser):
    parser.add_argument(
        "-n",
        "--project",
        help="Project Name",
        default="frappe",
    )
    return parser


def add_setup_options(parser: argparse.ArgumentParser):
    parser.add_argument(
        "-a",
        "--app",
        dest="apps",
        default=[],
        help="list of app(s) to be installed",
        action="append",
    )
    parser.add_argument(
        "-s",
        "--sitename",
        help="Site Name(s) for your production bench",
        default=[],
        action="append",
        dest="sites",
    )
    parser.add_argument("-e", "--email", help="Add email for the SSL.")

    return parser


def add_common_parser(parser: argparse.ArgumentParser):
    parser = add_project_option(parser)
    parser.add_argument(
        "-g",
        "--backup-schedule",
        help='Backup schedule cronstring, default: "@every 6h"',
        default="@every 6h",
    )
    parser.add_argument("-i", "--image", help="Full Image Name")
    # FIX #3: Ensure the default is correct and type is string
    parser.add_argument(
        "-m", "--http-port", help="Http port in case of no-ssl", default="8080"
    )
    parser.add_argument("-q", "--no-ssl", action="store_true", help="No https")
    parser.add_argument(
        "--no-traefik-labels",
        action="store_false",
        dest="traefik_labels",
        default=True,
        help="Disable Traefik labels for external proxy (default is enabled)."
    )
    parser.add_argument(
        "--host-backup-path",
        help="Override backup destination to a host directory (Default: /home/ubuntu/backup/erpdata)",
        default="/home/ubuntu/backup/erpdata",
    )
    parser.add_argument(
        "-v",
        "--version",
        help="ERPNext or image version to install, defaults to latest stable",
    )
    parser.add_argument(
        "-l",
        "--force-pull",
        action="store_true",
        help="Force pull frappe_docker",
    )
    return parser


def add_build_parser(subparsers: argparse.ArgumentParser):
    parser = subparsers.add_parser("build", help="Build custom images")
    parser = add_common_parser(parser)
    parser = add_setup_options(parser)
    parser.add_argument(
        "-p",
        "--push",
        help="Push the built image to registry",
        action="store_true",
    )
    parser.add_argument(
        "-r",
        "--frappe-path",
        help="Frappe Repository to use, default: https://github.com/frappe/frappe",
        default="https://github.com/frappe/frappe",
    )
    parser.add_argument(
        "-b",
        "--frappe-branch",
        help="Frappe branch to use, default: version-15",
        default="version-15",
    )
    parser.add_argument(
        "-j",
        "--apps-json",
        help="Path to apps json, default: frappe_docker/development/apps-example.json",
        default="frappe_docker/development/apps-example.json",
    )
    parser.add_argument(
        "-t",
        "--tag",
        dest="tags",
        help="Full Image Name(s), default: custom-apps:latest",
        action="append",
    )
    parser.add_argument(
        "-c",
        "--containerfile",
        help="Path to Containerfile: images/custom/Containerfile",
        default="images/custom/Containerfile",
    )
    parser.add_argument(
        "-y",
        "--python-version",
        help="Python Version, default: 3.11.6",
        default="3.11.6",
    )
    parser.add_argument(
        "-d",
        "--node-version",
        help="NodeJS Version, default: 18.18.2",
        default="18.18.2",
    )
    parser.add_argument(
        "-x",
        "--deploy",
        help="Deploy after build",
        action="store_true",
    )
    parser.add_argument(
        "-u",
        "--upgrade",
        help="Upgrade after build",
        action="store_true",
    )


def add_deploy_parser(subparsers: argparse.ArgumentParser):
    parser = subparsers.add_parser("deploy", help="Deploy using compose")
    parser = add_common_parser(parser)
    parser = add_setup_options(parser)


def add_develop_parser(subparsers: argparse.ArgumentParser):
    parser = subparsers.add_parser("develop", help="Development setup using compose")
    parser.add_argument(
        "-n", "--project", default="frappe", help="Compose project name"
    )


def add_upgrade_parser(subparsers: argparse.ArgumentParser):
    parser = subparsers.add_parser("upgrade", help="Upgrade existing project")
    parser = add_common_parser(parser)


def add_exec_parser(subparsers: argparse.ArgumentParser):
    parser = subparsers.add_parser("exec", help="Exec into existing project")
    parser = add_project_option(parser)


def get_args_parser():
    parser = argparse.ArgumentParser(
        description="Easy install script for Frappe Framework"
    )
    # Setup sub-commands
    subparsers = parser.add_subparsers(dest="subcommand")
    # Build command
    add_build_parser(subparsers)
    # Deploy command
    add_deploy_parser(subparsers)
    # Upgrade command
    add_upgrade_parser(subparsers)
    # Develop command
    add_develop_parser(subparsers)
    # Exec command
    add_exec_parser(subparsers)

    return parser


if __name__ == "__main__":
    parser = get_args_parser()
    if len(sys.argv) == 1:
        parser.print_help(sys.stderr)
        sys.exit(1)

    args = parser.parse_args()

    # Handle force-pull option
    if (
        args.subcommand != "exec"
        and args.force_pull
        and os.path.exists(get_frappe_docker_path())
    ):
        cprint("\nForce pull frappe_docker again\n", level=2)
        shutil.rmtree(get_frappe_docker_path(), ignore_errors=True)

    # Dispatch commands
    if args.subcommand == "build":
        build_image(
            push=args.push,
            frappe_path=args.frappe_path,
            frappe_branch=args.frappe_branch,
            apps_json_path=args.apps_json,
            tags=args.tags,
            containerfile_path=args.containerfile,
            python_version=args.python_version,
            node_version=args.node_version,
        )
        if args.deploy:
            setup_prod(
                project=args.project,
                sites=args.sites,
                email=args.email,
                cronstring=args.backup_schedule,
                version=args.version,
                image=args.image,
                apps=args.apps,
                is_https=not args.no_ssl,
                http_port=args.http_port,
                is_traefik_labels=args.traefik_labels,
                host_backup_path=args.host_backup_path,
            )
        elif args.upgrade:
            update_prod(
                project=args.project,
                version=args.version,
                image=args.image,
                cronstring=args.backup_schedule,
                is_https=not args.no_ssl,
                http_port=args.http_port,
                is_traefik_labels=args.traefik_labels,
                host_backup_path=args.host_backup_path,
            )

    elif args.subcommand == "deploy":
        cprint("\nSetting Up Production Instance\n", level=2)
        logging.info("Running Production Setup")
        if args.email and "example.com" in args.email:
            cprint("Emails with example.com not acceptable", level=1)
            sys.exit(1)
        setup_prod(
            project=args.project,
            sites=args.sites,
            email=args.email,
            version=args.version,
            cronstring=args.backup_schedule,
            image=args.image,
            apps=args.apps,
            is_https=not args.no_ssl,
            http_port=args.http_port,
            is_traefik_labels=args.traefik_labels,
            host_backup_path=args.host_backup_path,
        )
    elif args.subcommand == "develop":
        cprint("\nSetting Up Development Instance\n", level=2)
        logging.info("Running Development Setup")
        setup_dev_instance(args.project)
    elif args.subcommand == "upgrade":
        cprint("\nUpgrading Production Instance\n", level=2)
        logging.info("Upgrading Development Setup")
        update_prod(
            project=args.project,
            version=args.version,
            image=args.image,
            is_https=not args.no_ssl,
            cronstring=args.backup_schedule,
            http_port=args.http_port,
            is_traefik_labels=args.traefik_labels,
            host_backup_path=args.host_backup_path,
        )
    elif args.subcommand == "exec":
        cprint(f"\nExec into {args.project} backend\n", level=2)
        logging.info(f"Exec into {args.project} backend")
        exec_command(
            project=args.project,
            command=["bash"],
            interactive_terminal=True,
        )