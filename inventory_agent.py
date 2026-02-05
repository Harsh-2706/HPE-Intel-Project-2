import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta
from io import BytesIO

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

from database import init_database, save_product, get_user_products, save_demand_history, get_demand_history, check_low_stock
from auth import init_session_state, login_page, logout
from email_alerts import email_settings_ui, check_and_send_low_stock_alerts
from csv_handler import upload_products_csv, upload_demand_csv, csv_export_ui
from forecasting import simple_forecast, get_forecast_summary

init_database()
init_session_state()
if 'dark_mode' not in st.session_state:
    st.session_state.dark_mode = False

st.markdown("""
<link href="https://cdn.jsdelivr.net/npm/tailwindcss@2.2.19/dist/tailwind.min.css" rel="stylesheet">
<style>
    .main-header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 1.5rem; border-radius: 0.75rem; margin-bottom: 1.5rem; color: white; }
    .dark-mode .main-header { background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%); }
    .metric-card { background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%); padding: 1.25rem; border-radius: 0.5rem; text-align: center; }
    .forecast-stable { background: linear-gradient(135deg, #84fab0 0%, #8fd3f4 100%); padding: 1rem; border-radius: 0.5rem; }
    .forecast-spike { background: linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%); padding: 1rem; border-radius: 0.5rem; }
    .forecast-crash { background: linear-gradient(135deg, #ff9a9e 0%, #fecfef 100%); padding: 1rem; border-radius: 0.5rem; }
    #MainMenu {visibility: hidden;} footer {visibility: hidden;}
    @media (max-width: 768px) { .main-header { padding: 1rem; font-size: 0.9rem; } }
</style>
""", unsafe_allow_html=True)

def toggle_theme():
    st.session_state.dark_mode = not st.session_state.dark_mode
    st.rerun()

if not st.session_state.authenticated:
    theme_class = "dark-mode" if st.session_state.dark_mode else ""
    st.markdown(f'<div class="{theme_class}"><div class="main-header"><h1>🧠 Inventory Management Agent</h1><p>Optimizes stock with demand forecasts & fast processing.</p></div></div>', unsafe_allow_html=True)
    if st.button("🌙" if not st.session_state.dark_mode else "☀️", key="theme_toggle"):
        toggle_theme()
    login_page()
    st.stop()

theme_class = "dark-mode" if st.session_state.dark_mode else ""
st.markdown(f'<div class="{theme_class}"><div class="main-header"><h1>🧠 Inventory Management Agent</h1><p>Welcome, {st.session_state.username}!</p></div></div>', unsafe_allow_html=True)

with st.sidebar:
    st.title("Navigation")
    st.caption("Tap ▶ in the top-left to reopen this menu")
    if st.button("🌙 Dark" if not st.session_state.dark_mode else "☀️ Light", use_container_width=True):
        toggle_theme()
    st.divider()
    page = st.radio("Select Page", ["Dashboard", "Single Product Optimization", "Bulk Optimization", "Products Management", "CSV Import/Export", "Email Settings"], label_visibility="collapsed")
    st.divider()
    if st.button("🚪 Logout", use_container_width=True):
        logout()

if page == "Dashboard":
    st.header("📊 Dashboard")
    products_df = get_user_products(st.session_state.user_id)
    if products_df.empty:
        st.info("No products yet. Go to Products Management or CSV Import.")
    else:
        col1, col2, col3, col4 = st.columns(4)
        with col1: st.metric("Total Products", len(products_df))
        with col2: st.metric("Total Stock", f"{int(products_df['current_stock'].sum()):,}")
        with col3: st.metric("Low Stock", len(check_low_stock(st.session_state.user_id)))
        with col4: st.metric("Avg EOQ", f"{int(products_df['eoq'].mean()):,}")
        low_stock_df = check_low_stock(st.session_state.user_id)
        if not low_stock_df.empty:
            st.warning("⚠️ Low Stock"); st.dataframe(low_stock_df[['product_name', 'current_stock', 'reorder_point']], use_container_width=True, hide_index=True)
        st.subheader("Recent Products")
        st.dataframe(products_df[['product_name', 'current_stock', 'reorder_point', 'eoq']].head(10), use_container_width=True, hide_index=True)

elif page == "Single Product Optimization":
    st.header("🚀 Single Product Optimization")
    products_df = get_user_products(st.session_state.user_id)
    if products_df.empty:
        st.warning("Add products first.")
    else:
        selected_product = st.selectbox("Select Product", products_df['product_name'].tolist())
        product_data = products_df[products_df['product_name'] == selected_product].iloc[0]
        product_id = product_data['id']
        demand_df = get_demand_history(product_id)
        if demand_df.empty:
            st.info("No demand history. Upload CSV or use sample.")
            if st.checkbox("Use sample data"):
                dates = pd.date_range(start='2025-01-01', periods=365, freq='D')
                demand = np.random.poisson(50, 365) + np.sin(np.arange(365) / 30) * 10
                demand_df = pd.DataFrame({'date': dates, 'demand': demand})
        else:
            st.success(f"Found {len(demand_df)} demand records")
        with st.expander("📤 Upload Demand CSV"):
            upload_demand_csv(product_id)
        if not demand_df.empty and len(demand_df) > 7:
            ts = demand_df.set_index('date')['demand']
            lead_time = st.slider("Lead Time (days)", 1, 14, int(product_data.get('lead_time', 7)))
            service_level = st.slider("Service Level %", 80, 99, int(product_data.get('service_level', 0.95) * 100)) / 100
            if st.button("🚀 Run Optimization", type="primary"):
                with st.spinner("Running..."):
                    try:
                        future_days = 30
                        forecast, trend, explanation, forecast_color = simple_forecast(ts, future_days)
                        summary = get_forecast_summary(ts, forecast, trend, forecast_color)
                        avg_demand = forecast.mean()
                        z_score = abs(np.percentile(forecast, 100 * (1 - service_level)))
                        reorder_point = avg_demand * lead_time + z_score * np.sqrt(lead_time)
                        safety_stock = z_score * np.sqrt(lead_time)
                        eoq = np.sqrt((2 * avg_demand * 100) / 0.5)
                        save_product(st.session_state.user_id, selected_product, int(product_data.get('current_stock', 0)),
                                    float(reorder_point), float(safety_stock), float(eoq), lead_time, service_level)
                        st.success("✅ Optimization Complete!")
                        st.markdown(f'<div class="forecast-{summary["category"]}"><h4>{summary["text"]}</h4><p>{explanation}</p></div>', unsafe_allow_html=True)
                        c1, c2, c3 = st.columns(3)
                        with c1: st.metric("EOQ", f"{int(eoq):,} units")
                        with c2: st.metric("Reorder Point", f"{reorder_point:.1f}")
                        with c3: st.metric("Safety Stock", f"{safety_stock:.1f}")
                        fig = go.Figure()
                        fig.add_trace(go.Scatter(x=ts.index, y=ts, mode='lines', name='Historical', line=dict(color='#667eea')))
                        future_dates = pd.date_range(start=ts.index[-1] + timedelta(1), periods=future_days)
                        color_map = {'green': '#10b981', 'orange': '#f59e0b', 'red': '#ef4444'}
                        fig.add_trace(go.Scatter(x=future_dates, y=forecast, mode='lines', name='Forecast', line=dict(color=color_map.get(forecast_color, '#667eea'))))
                        fig.add_hline(y=reorder_point, line_dash="dash", annotation_text="Reorder Point", line_color='red')
                        fig.update_layout(title="Demand Forecast", xaxis_title="Date", yaxis_title="Demand", hovermode='x unified', template='plotly_white')
                        st.plotly_chart(fig, use_container_width=True)
                    except Exception as e:
                        st.error(str(e))

elif page == "Bulk Optimization":
    st.header("📊 Bulk Optimization")
    products_df = get_user_products(st.session_state.user_id)
    if products_df.empty:
        st.warning("Add products first.")
    else:
        lead_time = st.slider("Lead Time (days)", 1, 14, 7, key="bulk_lt")
        service_level = st.slider("Service Level %", 80, 99, 95, key="bulk_sl") / 100
        if st.button("🚀 Run Bulk Optimization", type="primary"):
            progress = st.progress(0)
            results = []
            for idx, row in products_df.iterrows():
                demand_df = get_demand_history(row['id'])
                if not demand_df.empty and len(demand_df) > 7:
                    try:
                        ts = demand_df.set_index('date')['demand']
                        forecast, _, _, _ = simple_forecast(ts, 30)
                        avg_demand = forecast.mean()
                        z = abs(np.percentile(forecast, 100 * (1 - service_level)))
                        rp = avg_demand * lead_time + z * np.sqrt(lead_time)
                        ss = z * np.sqrt(lead_time)
                        eoq = np.sqrt((2 * avg_demand * 100) / 0.5)
                        save_product(st.session_state.user_id, row['product_name'], int(row.get('current_stock', 0)), float(rp), float(ss), float(eoq), lead_time, service_level)
                        results.append({'Product': row['product_name'], 'Current Stock': int(row.get('current_stock', 0)), 'EOQ': int(eoq), 'Reorder Point': f"{rp:.1f}", 'Safety Stock': f"{ss:.1f}", 'Status': '✅ Optimized'})
                    except:
                        results.append({'Product': row['product_name'], 'Current Stock': int(row.get('current_stock', 0)), 'EOQ': 'N/A', 'Reorder Point': 'N/A', 'Safety Stock': 'N/A', 'Status': '❌ Failed'})
                progress.progress((idx + 1) / len(products_df))
            if results:
                results_df = pd.DataFrame(results)
                st.success(f"✅ Optimized {len([r for r in results if r['Status'] == '✅ Optimized'])} products")
                st.dataframe(results_df, use_container_width=True, hide_index=True)
                if REPORTLAB_AVAILABLE and st.button("📄 Export PDF Report"):
                    buffer = BytesIO()
                    doc = SimpleDocTemplate(buffer, pagesize=letter)
                    styles = getSampleStyleSheet()
                    elements = [Paragraph("Bulk Optimization Report", styles['Title']), Spacer(1, 12)]
                    table_data = [['Product', 'Current Stock', 'EOQ', 'Reorder Point', 'Safety Stock', 'Status']]
                    for r in results:
                        table_data.append([r['Product'], str(r['Current Stock']), str(r['EOQ']), r['Reorder Point'], r['Safety Stock'], r['Status']])
                    t = Table(table_data)
                    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.grey), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, 0), 12), ('BOTTOMPADDING', (0, 0), (-1, 0), 12), ('BACKGROUND', (0, 1), (-1, -1), colors.beige), ('GRID', (0, 0), (-1, -1), 1, colors.black)]))
                    elements.append(t)
                    doc.build(elements)
                    buffer.seek(0)
                    st.download_button("⬇️ Download PDF", data=buffer, file_name=f"bulk_optimization_{datetime.now().strftime('%Y%m%d')}.pdf", mime="application/pdf")
                elif not REPORTLAB_AVAILABLE:
                    st.info("Install reportlab for PDF export: pip install reportlab")

elif page == "Products Management":
    st.header("📦 Products Management")
    tab1, tab2 = st.tabs(["View", "Add"])
    with tab1:
        products_df = get_user_products(st.session_state.user_id)
        if not products_df.empty:
            st.dataframe(products_df[['product_name', 'current_stock', 'reorder_point', 'safety_stock', 'eoq', 'lead_time', 'service_level']], use_container_width=True, hide_index=True)
        else:
            st.info("No products. Add below or import CSV.")
    with tab2:
        with st.form("add_product"):
            product_name = st.text_input("Product Name *")
            current_stock = st.number_input("Current Stock", min_value=0, value=0)
            reorder_point = st.number_input("Reorder Point", min_value=0.0, value=0.0)
            safety_stock = st.number_input("Safety Stock", min_value=0.0, value=0.0)
            eoq = st.number_input("EOQ", min_value=0.0, value=0.0)
            lead_time = st.number_input("Lead Time (days)", min_value=1, value=7)
            service_level = st.slider("Service Level", 0.80, 0.99, 0.95)
            if st.form_submit_button("Add Product") and product_name:
                save_product(st.session_state.user_id, product_name, int(current_stock), float(reorder_point), float(safety_stock), float(eoq), int(lead_time), float(service_level))
                st.success("Product added!")
                st.rerun()

elif page == "CSV Import/Export":
    st.header("📤📥 CSV Import/Export")
    tab1, tab2 = st.tabs(["Import", "Export"])
    with tab1:
        upload_products_csv(st.session_state.user_id)
    with tab2:
        csv_export_ui(st.session_state.user_id)

elif page == "Email Settings":
    st.header("📧 Email Settings")
    email_config = email_settings_ui()
    if email_config and email_config.get('sender_email') and email_config.get('sender_password'):
        st.divider()
        if st.button("Send Low Stock Alert Email", type="primary"):
            from database import get_db_connection
            with get_db_connection() as conn:
                cur = conn.cursor()
                cur.execute("SELECT email FROM users WHERE id = ?", (st.session_state.user_id,))
                row = cur.fetchone()
                user_email = row['email'] if row and row['email'] else None
            if user_email:
                if check_and_send_low_stock_alerts(st.session_state.user_id, user_email):
                    st.success("Alert email sent!")
                else:
                    st.info("No low stock items or send failed.")
            else:
                st.warning("Set your email in profile or .env SMTP_RECIPIENT_EMAIL")
