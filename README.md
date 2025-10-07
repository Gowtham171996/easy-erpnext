# EasyInstaller for Frappe/ERPNext

A modular Python package that simplifies the deployment and management of Frappe/ERPNext installations using Docker. This tool handles everything from development environments to production deployments with various configuration options.

## Features

- 🚀 **Easy Deployment**: Deploy Frappe/ERPNext instances with a single command
- 🛠 **Development Setup**: Quick setup for development environments
- 🔒 **SSL Support**: Built-in SSL configuration with Let's Encrypt
- 📦 **Docker Integration**: Complete Docker-based deployment
- 🔄 **Backup System**: Automated backup configuration with customizable schedules
- 🌐 **Multi-site Support**: Handle multiple sites in a single installation
- 🔌 **Traefik Integration**: Advanced proxy configuration with Traefik
- 🎨 **Custom Images**: Support for custom Docker images and versions

## Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/easyinstallerp.git
cd easyinstallerp

# Install the package
pip install -e .
```

## Usage Examples

### 1. Production Deployment

```bash
# Basic deployment with SSL
easy-install deploy \
  --project=myproject \
  --sitename='mysite.example.com' \
  --email='admin@example.com' \
  --app=frappe \
  --app=erpnext

# Deployment without SSL (HTTP only)
easy-install deploy \
  --project=myproject \
  --http-port=8086 \
  --sitename='mysite.example.com' \
  --app=frappe \
  --app=erpnext \
  --no-ssl

# Deployment with custom backup path
easy-install deploy \
  --project=myproject \
  --sitename='mysite.example.com' \
  --host-backup-path='/custom/backup/path' \
  --backup-schedule='@daily'
```

### 2. Development Setup

```bash
# Basic development setup
easy-install develop --project=myproject
```

### 3. Upgrade Existing Installation

```bash
# Upgrade to latest version
easy-install upgrade \
  --project=myproject \
  --version=latest

# Upgrade with specific version
easy-install upgrade \
  --project=myproject \
  --version=v14.0.0
```

### 4. Execute Commands in Container

```bash
# Open a shell in the backend container
easy-install exec --project=myproject
```

## Command Line Options

### Common Options
- `--project`: Project name (default: "frappe")
- `--version`: ERPNext version to install (default: latest)
- `--http-port`: HTTP port for non-SSL setup
- `--no-ssl`: Disable HTTPS
- `--host-backup-path`: Custom backup directory path
- `--backup-schedule`: Backup schedule in cron format (default: "@every 6h")

### Deploy-specific Options
- `--sitename`: Site name(s) for your installation
- `--email`: Email for SSL certificate
- `--app`: App(s) to install (can be specified multiple times)
- `--no-traefik-labels`: Disable Traefik labels for external proxy

## Directory Structure

```
easyinstallerp/
├── easyinstaller/
│   ├── __init__.py      # Package initialization
│   ├── cli.py           # Command line interface
│   ├── config.py        # Configuration management
│   ├── constants.py     # Global constants
│   ├── docker_ops.py    # Docker operations
│   ├── site_ops.py      # Site management
│   └── utils.py         # Utility functions
├── README.md            # This file
├── run.py              # Direct script runner
└── setup.py            # Package setup
```

## Requirements

- Python 3.6 or higher
- Docker
- Internet connection for downloading images and dependencies

## Environment Setup

The tool handles different environments:

### Production
- Automatically sets up Docker containers
- Configures Nginx, MariaDB, and Redis
- Sets up SSL if enabled
- Configures backup system

### Development
- Sets up development containers
- Mounts local directories
- Enables live code reloading
- Provides development tools

## Backup System

Backups are scheduled using cron expressions:
- `@every 6h` (default)
- `@daily`
- `@weekly`
- Custom cron expressions (e.g., "0 2 * * *" for 2 AM daily)

## Troubleshooting

1. **Logs**: Check `easy-install.log` for detailed logs
2. **Docker Issues**: Verify Docker is running with `docker ps`
3. **SSL Problems**: Ensure correct email is provided
4. **Port Conflicts**: Check if specified ports are available

## Contributing

1. Fork the repository
2. Create your feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## License

MIT License - See LICENSE file for details