import streamlit as st
import pandas as pd
from database import save_product, get_user_products, save_demand_history, get_demand_history

def upload_products_csv(user_id: int):
    st.subheader("📤 Upload Products CSV")
    uploaded_file = st.file_uploader("Choose a CSV file", type=['csv'], key="products_csv")
    if uploaded_file is None:
        return
    try:
        encodings = ['utf-8', 'cp1252', 'latin1', 'iso-8859-1']
        df = None
        for enc in encodings:
            try:
                uploaded_file.seek(0)
                df = pd.read_csv(uploaded_file, encoding=enc)
                st.success(f"✅ Loaded with {enc} ({len(df)} rows)")
                break
            except UnicodeDecodeError:
                continue
        if df is None:
            uploaded_file.seek(0)
            df = pd.read_csv(uploaded_file, encoding='latin1')
            st.warning("⚠️ Used latin1 fallback")
        st.dataframe(df.head(), use_container_width=True)

        st.subheader("📋 Map column names")
        csv_cols = list(df.columns)
        skip_option = "— Skip"
        options = [skip_option] + csv_cols
        default_name_idx = csv_cols.index('product_name') if 'product_name' in df.columns else 0
        product_name_col = st.selectbox("Product name *", options=csv_cols, index=default_name_idx, key="map_product_name")
        col_a, col_b = st.columns(2)
        with col_a:
            current_stock_col = st.selectbox("Current stock", options, index=0, key="map_current_stock")
            reorder_point_col = st.selectbox("Reorder point", options, index=0, key="map_reorder_point")
            safety_stock_col = st.selectbox("Safety stock", options, index=0, key="map_safety_stock")
        with col_b:
            eoq_col = st.selectbox("EOQ", options, index=0, key="map_eoq")
            lead_time_col = st.selectbox("Lead time (days)", options, index=0, key="map_lead_time")
            service_level_col = st.selectbox("Service level", options, index=0, key="map_service_level")

        def _get(row, col, default):
            if col is None or col == skip_option:
                return default
            try:
                return row[col]
            except (KeyError, TypeError):
                return default
        def _num(val, default):
            try:
                if val is None or (isinstance(val, str) and (val or "").strip() == ""):
                    return default
                return float(val)
            except (ValueError, TypeError):
                return default

        if st.button("✅ Import Products", type="primary"):
            progress = st.progress(0)
            imported = 0
            for idx, row in df.iterrows():
                product_name = str(_get(row, product_name_col, "")).strip()
                if not product_name:
                    continue
                current_stock = int(_num(_get(row, current_stock_col, 0), 0)) if current_stock_col != skip_option else 0
                reorder_point = _num(_get(row, reorder_point_col, 0), 0.0) if reorder_point_col != skip_option else 0.0
                safety_stock = _num(_get(row, safety_stock_col, 0), 0.0) if safety_stock_col != skip_option else 0.0
                eoq = _num(_get(row, eoq_col, 0), 0.0) if eoq_col != skip_option else 0.0
                lead_time = int(_num(_get(row, lead_time_col, 7), 7)) if lead_time_col != skip_option else 7
                service_level = _num(_get(row, service_level_col, 0.95), 0.95) if service_level_col != skip_option else 0.95
                save_product(user_id, product_name, current_stock, reorder_point, safety_stock, eoq, lead_time, service_level)
                imported += 1
                progress.progress((idx + 1) / len(df))
            st.success(f"🎉 Imported {imported} products!")
            st.rerun()
    except Exception as e:
        st.error(f"❌ Error: {str(e)}")

def upload_demand_csv(product_id: int):
    st.subheader("📤 Upload Demand History CSV")
    uploaded_file = st.file_uploader("Choose a CSV file", type=['csv'], key=f"demand_csv_{product_id}")
    if uploaded_file is None:
        return
    try:
        encodings = ['utf-8', 'cp1252', 'latin1', 'iso-8859-1']
        df = None
        for enc in encodings:
            try:
                uploaded_file.seek(0)
                df = pd.read_csv(uploaded_file, encoding=enc)
                break
            except UnicodeDecodeError:
                continue
        if df is None:
            uploaded_file.seek(0)
            df = pd.read_csv(uploaded_file, encoding='latin1')
        st.dataframe(df.head(), use_container_width=True)
        csv_cols_d = list(df.columns)
        default_date_idx = csv_cols_d.index('date') if 'date' in df.columns else 0
        default_demand_idx = csv_cols_d.index('demand') if 'demand' in df.columns else min(1, len(csv_cols_d) - 1)
        date_col = st.selectbox("Date *", options=csv_cols_d, index=default_date_idx, key=f"map_date_{product_id}")
        demand_col = st.selectbox("Demand *", options=csv_cols_d, index=default_demand_idx, key=f"map_demand_{product_id}")
        if st.button("✅ Import Demand History", type="primary", key=f"import_demand_{product_id}"):
            progress = st.progress(0)
            imported = 0
            for idx, row in df.iterrows():
                try:
                    save_demand_history(product_id, str(row[date_col]), int(float(row[demand_col])))
                    imported += 1
                except (ValueError, TypeError):
                    pass
                progress.progress((idx + 1) / len(df))
            st.success(f"🎉 Imported {imported} demand records!")
            st.rerun()
    except Exception as e:
        st.error(f"❌ Error: {str(e)}")

def csv_export_ui(user_id: int):
    st.subheader("📥 Export Data")
    products_df = get_user_products(user_id)
    if products_df.empty:
        st.warning("No products to export")
        return
    col1, col2 = st.columns(2)
    with col1:
        export_df = products_df.drop(columns=['id', 'user_id', 'created_at', 'updated_at'], errors='ignore')
        st.download_button(
            "⬇️ Download Products CSV",
            data=export_df.to_csv(index=False, encoding='utf-8'),
            file_name=f"products_{pd.Timestamp.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            key="dl_products"
        )
    with col2:
        st.download_button(
            "⬇️ Download All Data",
            data=products_df.to_csv(index=False, encoding='utf-8'),
            file_name=f"inventory_data_{pd.Timestamp.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            key="dl_all"
        )
