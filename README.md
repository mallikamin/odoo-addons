# Odoo Custom Addons

Custom Odoo modules for KS Consulting.

## Modules

### Asset Tracker
Track company assets, assignments, and maintenance schedules.

### Document AI Parser
AI-powered document parsing with OCR and LLM extraction. Supports:
- **CNIC** (National ID Cards) - Urdu + English
- **Sale Agreements** (بیع نامہ) - Urdu contracts
- **Payment Receipts** - Mixed language

**Tech Stack:**
- EasyOCR for multi-language OCR (Urdu + English)
- Ollama for LLM-based entity extraction
- OpenCV for image preprocessing

## Local Development

### Prerequisites
- Docker Desktop
- Ollama running locally with Mistral model:
  ```bash
  ollama run mistral:7b-instruct-v0.2-q4_K_M
  ```

### First Time Setup

```bash
# Build and start (first time takes ~10 min for OCR models)
docker-compose up -d --build

# Access Odoo
open http://localhost:8069

# Create database:
# - Database Name: odoo-dev
# - Email: admin@example.com
# - Password: admin
# - Demo Data: checked

# Install modules:
# Apps → Update Apps List → Search module name → Install
```

### After Code Changes

```bash
# Restart Odoo to load changes
docker-compose restart odoo

# In Odoo:
# Apps → [Module Name] → Upgrade
```

## Document AI Usage

1. **Configure Ollama URL** (if different from default):
   - Settings → Technical → System Parameters
   - Add: `document_ai.ollama_url` = `http://host.docker.internal:11434`

2. **Upload Documents**:
   - Document AI → Upload Documents
   - Select document type or leave for auto-classification
   - Click "Upload & Process"

3. **Review Extractions**:
   - Document AI → Pending Review
   - Check extracted fields
   - Correct any errors (corrections feed learning system)
   - Mark as Done

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Upload    │────▶│ Preprocess  │────▶│    OCR      │
│  (PDF/IMG)  │     │  (OpenCV)   │     │  (EasyOCR)  │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                               │
┌─────────────┐     ┌─────────────┐     ┌──────▼──────┐
│   Odoo      │◀────│   Review    │◀────│   Ollama    │
│   Models    │     │  & Correct  │     │   LLM NER   │
└─────────────┘     └─────────────┘     └─────────────┘
```

## Module Development Workflow

1. Make changes to module files
2. Restart Odoo: `docker-compose restart odoo`
3. Update module: Apps → [Module] → Upgrade
4. Test changes
5. Commit and push

## Git Workflow

```bash
git add .
git commit -m "feat: description"
git push origin master
```
