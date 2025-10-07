"""Utility functions for logging and general operations."""

import logging
import math
import os
import secrets
from typing import Dict, List

from .constants import CRED, CGRN, CYLW, RESET

def cprint(*args, level: int = 1):
    """
    logs colorful messages
    level = 1 : RED (Errors/Critical)
    level = 2 : GREEN (Success/Confirmation)
    level = 3 : YELLOW (Warnings/Information)

    default level = 1
    """
    message = " ".join(map(str, args))
    if level == 1:
        print(CRED, message, RESET)
        logging.error(message)
    if level == 2:
        print(CGRN, message, RESET)
        logging.info(message)
    if level == 3:
        print(CYLW, message, RESET)
        logging.warning(message)

def generate_pass(length: int = 12) -> str:
    """Generate random hash using best available randomness source."""
    if not length:
        length = 56
    return secrets.token_hex(math.ceil(length / 2))[:length]

def get_from_env(dir: str, file: str) -> Dict:
    """Read environment variables from a file."""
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
    """Write environment variables to a file."""
    # Quoting sites is necessary for multi-site setups in the .env file
    quoted_sites = ",".join([f"`{site}`" for site in sites]).strip(",")

    # Safely get ERPNEXT_VERSION from example.env if not provided
    example_env = get_from_env(frappe_docker_dir, "example.env")
    erpnext_version = erpnext_version or example_env.get("ERPNEXT_VERSION", "latest")

    env_file_lines = [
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

    # Always include HTTP port for direct access
    env_file_lines.append(f"HTTP_PUBLISH_PORT={http_port}\n")

    if custom_image:
        env_file_lines.append(f"CUSTOM_IMAGE={custom_image}\n")

    if custom_tag:
        env_file_lines.append(f"CUSTOM_TAG={custom_tag}\n")

    with open(os.path.join(out_file), "w") as f:
        f.writelines(env_file_lines)