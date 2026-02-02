# Odoo Custom Addons

Custom Odoo modules for KS Consulting.

## Modules

### Asset Tracker
Track company assets, assignments, and maintenance schedules.

## Local Development

```bash
# Start Odoo + PostgreSQL
docker-compose up -d

# Access Odoo
open http://localhost:8069

# First time setup:
# - Create database: odoo-dev
# - Master password: admin
# - Email: admin@example.com
# - Password: admin

# Install module:
# Apps → Update Apps List → Search "Asset Tracker" → Install
```

## Odoo.sh Deployment

Push to connected GitHub repo → Auto-deploys to staging/production.

## Module Development Workflow

1. Make changes to module files
2. Restart Odoo: `docker-compose restart odoo`
3. Update module: Apps → Asset Tracker → Upgrade
4. Test changes
5. Commit and push
