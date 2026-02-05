import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import streamlit as st
from database import check_low_stock
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def get_smtp_config():
    return {
        'sender_email': os.getenv('SMTP_SENDER_EMAIL', ''),
        'sender_password': os.getenv('SMTP_SENDER_PASSWORD', ''),
        'smtp_server': os.getenv('SMTP_SERVER', 'smtp.gmail.com'),
        'smtp_port': int(os.getenv('SMTP_PORT', '587')),
    }

def send_email_alert(recipient_email: str, subject: str, body: str):
    config = get_smtp_config()
    if not config['sender_email'] or not config['sender_password']:
        st.warning("SMTP not configured. Set SMTP_SENDER_EMAIL and SMTP_SENDER_PASSWORD in .env")
        return False
    try:
        msg = MIMEMultipart()
        msg['From'] = config['sender_email']
        msg['To'] = recipient_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'html'))
        server = smtplib.SMTP(config['smtp_server'], config['smtp_port'])
        server.starttls()
        server.login(config['sender_email'], config['sender_password'])
        server.sendmail(config['sender_email'], recipient_email, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        st.error(f"Error sending email: {str(e)}")
        return False

def check_and_send_low_stock_alerts(user_id: int, user_email: str):
    low_stock_products = check_low_stock(user_id)
    if not low_stock_products.empty and user_email:
        product_list = "".join(
            f"<li><strong>{row['product_name']}</strong>: Stock {row['current_stock']}, Reorder {row['reorder_point']}</li>"
            for _, row in low_stock_products.iterrows()
        )
        subject = "⚠️ Low Stock Alert - Inventory Management"
        body = f"<html><body><h2>Low Stock Alert</h2><p>Products below reorder point:</p><ul>{product_list}</ul><p><small>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</small></p></body></html>"
        return send_email_alert(user_email, subject, body)
    return False

def email_settings_ui():
    st.subheader("📧 Email Alert Settings")
    config = get_smtp_config()
    with st.expander("SMTP Configuration Status"):
        st.success(f"✅ Sender: {config['sender_email']}") if config['sender_email'] else st.warning("⚠️ SMTP_SENDER_EMAIL not set")
        st.success("✅ Password set") if config['sender_password'] else st.warning("⚠️ SMTP_SENDER_PASSWORD not set")
        st.info(f"Server: {config['smtp_server']}:{config['smtp_port']}. Configure via .env (see .env.example)")
    return config
