# Inventory Management Agent

A comprehensive inventory management system with demand forecasting, optimization, and email alerts.

## Features

- **SQLite Database** (`users.db`) with auto-schema migration
- **User Authentication** with bcrypt password hashing
- **CSV Import/Export** with column mapping for products and demand history
- **Email Alerts** for low stock (SMTP via .env)
- **Responsive Dashboard** with Tailwind CSS and dark theme toggle
- **Simplified Forecasting** (moving average + trend), plain English + color-coded
- **Bulk Optimization** and PDF report export (reportlab)

## Setup

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Environment**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your SMTP credentials (e.g. Gmail App Password).

3. **Run**
   ```bash
   streamlit run inventory_agent.py
   ```

## CSV formats

- **Products:** `product_name` required; optional: `current_stock`, `reorder_point`, `safety_stock`, `eoq`, `lead_time`, `service_level`. Use "Map column names" when headers differ.
- **Demand:** `date` and `demand` columns (or map in UI).

## Database

Uses `users.db` (SQLite). Tables: users, products, demand_history, sessions, low_stock_alerts. Schema migrates on first run.

## Documentation

- [System Architecture](ARCHITECTURE.md) - Detailed explanation of the system design.

## License

MIT - See [LICENSE](LICENSE) for details.
