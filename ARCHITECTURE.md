# System Architecture

## Overview
The **Inventory Management Agent** is a Streamlit-based web application designed to optimize stock levels using statistical forecasting methods. It integrates a SQLite database for persistence, user authentication for security, and interactive visualizations for data analysis.

## Key Components

### 1. Frontend (Streamlit)
- **Framework**: `streamlit` for rapid UI development.
- **Styling**: Custom CSS and minimal Tailwind classes injected via `st.markdown`.
- **Navigation**: Sidebar-based navigation handling routing between Dashboard, Optimization, and Settings.

### 2. Backend Logic
- **`inventory_agent.py`**: The main entry point acting as the controller. It routes user actions to specific logic handlers.
- **`forecasting.py`**:
  - **Algorithm**: Uses a hybrid approach of Moving Average (7-day window) and Linear Regression (Trend Line) to predict future demand.
  - **Logic**: Calculates Z-scores for safety stock based on service level probabilities (Normal Distribution assumption).

### 3. Data Persistence (`database.py`)
- **Database**: `SQLite` (`users.db`).
- **ORM-lite**: Custom SQL wrapper functions using `sqlite3` driver.
- **Schema**:
  - `users`: Auth credentials (bcrypt hashed).
  - `products`: Inventory items with calculated metrics (EOQ, Reorder Point).
  - `demand_history`: Time-series data for forecasting.
  - `sessions`: Session management tokens.

### 4. Security
- **Authentication**: Session-based auth with `bcrypt` password hashing.
- **Environment**: SMTP credentials managed via `.env` file (not committed to version control).

## specialized Modules
- **`csv_handler.py`**: Handles ETL (Extract, Transform, Load) operations for bulk data import. Includes robust encoding detection (utf-8, latin1, etc.) and dynamic column mapping.
- **`email_alerts.py`**: Background check logic to send SMTP emails when `current_stock < reorder_point`.

## Data Flow
1. **User Login** -> Session Token generated -> Stored in `st.session_state`.
2. **Data Input** -> User uploads CSV or inputs manually -> Logic validates & sanitizes -> SQL `INSERT/UPDATE`.
3. **Forecasting** -> Logic queries `demand_history` -> `forecasting.simple_forecast()` computes trend -> Results rendered in Plotly chart.
4. **Alerts** -> System checks `check_low_stock()` -> Triggers `send_email` if criteria met.

## Deployment
- **Live Demo**: [inventory-management-harsh-2706.streamlit.app](https://inventory-management-harsh-2706.streamlit.app/)
- **Local**: Runs on `localhost:8501` via `streamlit run inventory_agent.py`.
- **Environment**: Hosted on Streamlit Community Cloud (connected to GitHub repository).
