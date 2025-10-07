"""Site operations and management for Frappe/ERPNext installations."""

import logging
import os
import subprocess
from typing import List, Tuple

from .utils import cprint

def create_site(
    sitename: str,
    project: str,
    db_pass: str,
    admin_pass: str,
    apps: List[str] = [],
):
    """Create a new Frappe/ERPNext site."""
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

        # Enable scheduler for the site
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
            "enable-scheduler"
        ]
        subprocess.run(scheduler_command, check=True)
        cprint(f"Scheduler successfully enabled for {sitename}.", level=2)

    except Exception as e:
        logging.error(f"Bench site creation or scheduler setup failed for {sitename}", exc_info=True)
        cprint(f"Bench Site creation or scheduler setup failed for {sitename}\n", e)

def migrate_site(project: str):
    """Migrate all sites in a project."""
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
    """Execute a command in the backend container."""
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