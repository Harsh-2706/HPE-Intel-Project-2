import streamlit as st
import secrets
from database import create_user, authenticate_user, create_session, delete_session

def generate_session_token() -> str:
    return secrets.token_urlsafe(32)

def init_session_state():
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'user_id' not in st.session_state:
        st.session_state.user_id = None
    if 'username' not in st.session_state:
        st.session_state.username = None
    if 'session_token' not in st.session_state:
        st.session_state.session_token = None

def login_page():
    tab1, tab2 = st.tabs(["Login", "Register"])
    with tab1:
        st.subheader("Login")
        username = st.text_input("Username", key="login_username")
        password = st.text_input("Password", type="password", key="login_password")
        if st.button("Login", type="primary"):
            user = authenticate_user(username, password)
            if user:
                session_token = generate_session_token()
                create_session(user['id'], session_token)
                st.session_state.authenticated = True
                st.session_state.user_id = user['id']
                st.session_state.username = user['username']
                st.session_state.session_token = session_token
                st.success("Login successful!")
                st.rerun()
            else:
                st.error("Invalid username or password")
    with tab2:
        st.subheader("Register")
        username = st.text_input("Username", key="register_username")
        password = st.text_input("Password", type="password", key="register_password")
        email = st.text_input("Email (optional)", key="register_email")
        if st.button("Register", type="primary"):
            if len(username) < 3:
                st.error("Username must be at least 3 characters")
            elif len(password) < 6:
                st.error("Password must be at least 6 characters")
            elif create_user(username, password, email):
                st.success("Registration successful! Please login.")
            else:
                st.error("Username already exists")

def logout():
    if st.session_state.session_token:
        delete_session(st.session_state.session_token)
    st.session_state.authenticated = False
    st.session_state.user_id = None
    st.session_state.username = None
    st.session_state.session_token = None
    st.rerun()
