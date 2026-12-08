"""CampusMate AI administrator registration and direct login.

New accounts are activated immediately. There is no approval or pending-request
workflow in this module.
"""
import re

import bcrypt
import streamlit as st

from database import (
    get_admin_by_email,
    register_admin,
    list_admins,
    delete_admin,
)


def _bootstrap_legacy_admin():
    """Import an existing administrator from Streamlit secrets if needed."""
    try:
        email = str(st.secrets.get("ADMIN_USERNAME", "")).strip().lower()
        password_hash = str(st.secrets.get("ADMIN_PASSWORD_HASH", "")).strip()
        bootstrap_email = str(
            st.secrets.get("BOOTSTRAP_ADMIN_EMAIL", "")
        ).strip().lower()
        bootstrap_password = str(
            st.secrets.get("BOOTSTRAP_ADMIN_PASSWORD", "")
        ).strip()

        if email and password_hash and get_admin_by_email(email) is None:
            with __import__("database").get_connection() as connection:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO admins
                    (name, email, password_hash, status, approved_at)
                    VALUES (?, ?, ?, 'approved', CURRENT_TIMESTAMP)
                    """,
                    ("Campus Management", email, password_hash),
                )
        elif (
            bootstrap_email
            and bootstrap_password
            and get_admin_by_email(bootstrap_email) is None
        ):
            hashed = bcrypt.hashpw(
                bootstrap_password.encode("utf-8"),
                bcrypt.gensalt(),
            ).decode("utf-8")
            with __import__("database").get_connection() as connection:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO admins
                    (name, email, password_hash, status, approved_at)
                    VALUES (?, ?, ?, 'approved', CURRENT_TIMESTAMP)
                    """,
                    ("Initial Campus Administrator", bootstrap_email, hashed),
                )
    except Exception as error:
        # Do not prevent the login page from loading if optional bootstrap
        # settings are absent. Database errors will surface during registration.
        print(f"Admin bootstrap note: {error}")


def is_admin_logged_in():
    return st.session_state.get("admin_authenticated", False) is True


def current_admin_email():
    return st.session_state.get("admin_email", "")


def show_admin_login():
    _bootstrap_legacy_admin()

    st.title("🔐 CampusMate AI — Admin Access")
    st.write("Management members can create an account and sign in immediately.")

    login_tab, create_tab = st.tabs(
        ["Admin Login", "Create Admin Account"]
    )

    with login_tab:
        with st.form("campusmate_admin_login_form"):
            email = st.text_input(
                "Email address", key="admin_login_email"
            ).strip().lower()
            password = st.text_input(
                "Password", type="password", key="admin_login_password"
            )
            submitted = st.form_submit_button(
                "Sign In", type="primary", use_container_width=True
            )

        if submitted:
            admin = get_admin_by_email(email)
            valid = False

            if admin:
                try:
                    valid = bcrypt.checkpw(
                        password.encode("utf-8"),
                        admin["password_hash"].encode("utf-8"),
                    )
                except (ValueError, TypeError, KeyError):
                    valid = False

            if valid:
                st.session_state["admin_authenticated"] = True
                st.session_state["admin_email"] = admin["email"]
                st.session_state["admin_name"] = admin["name"]
                st.success("Login successful.")
                st.rerun()
            else:
                st.error("Invalid email address or password.")

    with create_tab:
        st.info(
            "Create your management account. Your account will be active "
            "immediately after successful registration."
        )

        with st.form("campusmate_admin_create_form"):
            name = st.text_input("Full name")
            new_email = st.text_input("Email address").strip().lower()
            new_password = st.text_input(
                "Create password", type="password"
            )
            confirm_password = st.text_input(
                "Confirm password", type="password"
            )
            create = st.form_submit_button(
                "Create Account", type="primary", use_container_width=True
            )

        if create:
            if not name.strip() or not new_email or not new_password:
                st.error("Please complete all fields.")
            elif not re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+", new_email
            ):
                st.error("Enter a valid email address.")
            elif len(new_password) < 8:
                st.error("Password must contain at least 8 characters.")
            elif new_password != confirm_password:
                st.error("Passwords do not match.")
            elif get_admin_by_email(new_email):
                st.error("An account with this email already exists.")
            else:
                password_hash = bcrypt.hashpw(
                    new_password.encode("utf-8"),
                    bcrypt.gensalt(),
                ).decode("utf-8")

                try:
                    register_admin(name.strip(), new_email, password_hash)
                    st.success(
                        "Account created successfully! You can now sign in "
                        "using the Admin Login tab."
                    )
                except Exception as error:
                    st.error(f"Could not create account: {error}")


def show_admin_approvals():
    """Compatibility function: show accounts only; no approval controls."""
    st.subheader("👥 Registered Administrators")
    try:
        admins = list_admins()
    except Exception as error:
        st.error(f"Could not load administrator accounts: {error}")
        return

    if not admins:
        st.info("No administrator accounts have been created yet.")
        return

    for admin in admins:
        col1, col2, col3 = st.columns([2, 3, 1])
        col1.write(admin["name"])
        col2.write(admin["email"])

        if col3.button("Remove", key=f"remove_admin_{admin['id']}"):
            try:
                delete_admin(admin["id"], current_admin_email())
                st.success(f"Removed {admin['email']}.")
                st.rerun()
            except ValueError as error:
                st.error(str(error))


def logout_admin():
    for key in ("admin_authenticated", "admin_email", "admin_name"):
        st.session_state.pop(key, None)
    st.session_state.pop("admin_login_attempts", None)
    st.rerun()
