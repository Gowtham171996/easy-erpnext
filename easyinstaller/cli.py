"""CLI module containing command line interface code."""

import argparse
import logging
import os
import sys
from shutil import rmtree
from typing import List

from .config import setup_dev_instance, setup_prod, update_prod
from .docker_ops import get_frappe_docker_path
from .site_ops import exec_command
from .utils import cprint

def add_project_option(parser: argparse.ArgumentParser):
    """Add project name option to parser."""
    parser.add_argument(
        "-n",
        "--project",
        help="Project Name",
        default="frappe",
    )
    return parser

def add_setup_options(parser: argparse.ArgumentParser):
    """Add setup-related options to parser."""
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
    """Add common options to parser."""
    parser = add_project_option(parser)
    parser.add_argument(
        "-g",
        "--backup-schedule",
        help='Backup schedule cronstring, default: "@every 6h"',
        default="@every 6h",
    )
    parser.add_argument("-i", "--image", help="Full Image Name")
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
        help="Override backup destination to a host directory",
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
    """Add build command parser."""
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
        help="Frappe Repository to use",
        default="https://github.com/frappe/frappe",
    )
    parser.add_argument(
        "-b",
        "--frappe-branch",
        help="Frappe branch to use",
        default="version-15",
    )
    parser.add_argument(
        "-j",
        "--apps-json",
        help="Path to apps json",
        default="frappe_docker/development/apps-example.json",
    )
    parser.add_argument(
        "-t",
        "--tag",
        dest="tags",
        help="Full Image Name(s)",
        action="append",
    )
    parser.add_argument(
        "-c",
        "--containerfile",
        help="Path to Containerfile",
        default="images/custom/Containerfile",
    )
    parser.add_argument(
        "-y",
        "--python-version",
        help="Python Version",
        default="3.11.6",
    )
    parser.add_argument(
        "-d",
        "--node-version",
        help="NodeJS Version",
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
    """Add deploy command parser."""
    parser = subparsers.add_parser("deploy", help="Deploy using compose")
    parser = add_common_parser(parser)
    parser = add_setup_options(parser)

def add_develop_parser(subparsers: argparse.ArgumentParser):
    """Add develop command parser."""
    parser = subparsers.add_parser("develop", help="Development setup using compose")
    parser.add_argument(
        "-n", "--project", default="frappe", help="Compose project name"
    )

def add_upgrade_parser(subparsers: argparse.ArgumentParser):
    """Add upgrade command parser."""
    parser = subparsers.add_parser("upgrade", help="Upgrade existing project")
    parser = add_common_parser(parser)

def add_exec_parser(subparsers: argparse.ArgumentParser):
    """Add exec command parser."""
    parser = subparsers.add_parser("exec", help="Exec into existing project")
    parser = add_project_option(parser)

def get_args_parser():
    """Create and return the argument parser."""
    parser = argparse.ArgumentParser(
        description="Easy install script for Frappe Framework"
    )
    subparsers = parser.add_subparsers(dest="subcommand")
    add_build_parser(subparsers)
    add_deploy_parser(subparsers)
    add_upgrade_parser(subparsers)
    add_develop_parser(subparsers)
    add_exec_parser(subparsers)
    return parser

def main():
    """Main entry point for the CLI."""
    # Set up logging
    logging.basicConfig(
        filename="easy-install.log",
        filemode="w",
        format="%(asctime)s - %(levelname)s - %(message)s",
        level=logging.INFO,
    )

    parser = get_args_parser()
    if len(sys.argv) == 1:
        parser.print_help(sys.stderr)
        sys.exit(1)

    args = parser.parse_args()

    # Handle force-pull option
    if (
        args.subcommand != "exec"
        and hasattr(args, 'force_pull')
        and args.force_pull
        and os.path.exists(get_frappe_docker_path())
    ):
        cprint("\nForce pull frappe_docker again\n", level=2)
        rmtree(get_frappe_docker_path(), ignore_errors=True)

    # Dispatch commands
    if args.subcommand == "deploy":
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
            is_https=True,  # Always true because Traefik handles HTTPS
            http_port=args.http_port,
            is_traefik_labels=True,  # Enable Traefik labels for HTTPS routing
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
            is_https=True,  # Always true because Traefik handles HTTPS
            cronstring=args.backup_schedule,
            http_port=args.http_port,
            is_traefik_labels=True,  # Enable Traefik labels for HTTPS routing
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