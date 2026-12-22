import streamlit as st
from datetime import date
import os
import requests
from dotenv import load_dotenv

from backend.auth import register_user, login_user
from backend.admin import (
    create_admin,
    admin_login,
    get_all_students,
    delete_report
)
from database.connection import get_connection, create_tables
from ai.matching import find_matching_items

load_dotenv(override=True)

# ==================================================
# PAGE SETTINGS
# ==================================================

st.set_page_config(
    page_title="Campus Find",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

create_tables()

# ==================================================
# CUSTOM CSS
# ==================================================

st.markdown("""
<style>

/* Main page */
.block-container {
    padding-top: 3rem;
    padding-bottom: 2rem;
}

/* Dashboard cards */
.dashboard-card {
    background-color: white;
    border: 1px solid #dddddd;
    border-radius: 12px;
    padding: 25px;
    min-height: 180px;
    margin-bottom: 12px;
}

.dashboard-card h2 {
    font-size: 27px;
    margin-bottom: 15px;
}

.dashboard-card p {
    font-size: 17px;
}

/* Buttons */
.stButton button {
    border-radius: 9px;
}

/* Metrics */
[data-testid="stMetric"] {
    background-color: white;
    padding: 15px;
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)

# ==================================================
# SESSION STATE
# ==================================================

defaults = {
    "logged_in": False,
    "user_email": "",
    "user_name": "",
    "admin_logged_in": False,
    "admin_username": "",
    "page": "Dashboard",
    "navigation_choice": "Dashboard",
    "ai_matches": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==================================================
# DATABASE SETUP
# ==================================================

def setup_database():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("PRAGMA table_info(items)")
    columns = [row["name"] for row in cursor.fetchall()]

    if "status" not in columns:
        cursor.execute("""
            ALTER TABLE items
            ADD COLUMN status TEXT NOT NULL DEFAULT 'Approved'
        """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS match_notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lost_id INTEGER NOT NULL,
            found_id INTEGER NOT NULL,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(lost_id, found_id)
        )
    """)

    conn.commit()
    conn.close()


setup_database()


# ==================================================
# EMAIL FUNCTION
# ==================================================

def send_match_email(owner_email, lost_item, found_item, location):

    api_key = os.getenv("BREVO_API_KEY", "").strip()
    sender_email = os.getenv("BREVO_SENDER_EMAIL", "").strip()

    if not api_key or not sender_email:
        return False, "Brevo API key or sender email is missing."

    url = "https://api.brevo.com/v3/smtp/email"

    headers = {
        "accept": "application/json",
        "api-key": api_key,
        "content-type": "application/json"
    }

    data = {
        "sender": {
            "name": "Campus Find",
            "email": sender_email
        },
        "to": [{"email": owner_email}],
        "subject": "Campus Find - Possible Lost Item Match",
        "textContent": f"""
Hello,

Good news!

The administrator has confirmed a possible match
for your lost item.

Lost Item: {lost_item}
Found Item: {found_item}
Found Location: {location}

Please contact your college administrator
to verify and collect your item.

Regards,
Campus Find Team
"""
    }

    try:

        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=20
        )

        if response.status_code in (200, 201, 202):
            return True, "Email sent successfully!"

        return False, f"Brevo error: {response.text}"

    except requests.RequestException as error:
        return False, str(error)


# ==================================================
# NOTIFICATION FUNCTIONS
# ==================================================

def notification_already_sent(lost_id, found_id):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id
        FROM match_notifications
        WHERE lost_id = ? AND found_id = ?
    """, (lost_id, found_id))

    result = cursor.fetchone()
    conn.close()

    return result is not None


def save_notification(lost_id, found_id):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO match_notifications
        (lost_id, found_id)
        VALUES (?, ?)
    """, (lost_id, found_id))

    conn.commit()
    conn.close()


def get_report_by_id(report_id):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM items
        WHERE id = ?
    """, (report_id,))

    report = cursor.fetchone()
    conn.close()

    return report


# ==================================================
# COMMON DATABASE FUNCTIONS
# ==================================================

def get_reports():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM items
        ORDER BY id DESC
    """)

    reports = cursor.fetchall()
    conn.close()

    return reports


def save_report(
    item_type,
    item_name,
    category,
    description,
    location,
    item_date,
    image
):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO items (
            user_email,
            item_type,
            item_name,
            category,
            description,
            location,
            item_date,
            image,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
    """, (
        st.session_state.user_email,
        item_type,
        item_name,
        category,
        description,
        location,
        str(item_date),
        image
    ))

    conn.commit()
    conn.close()


def update_report_status(report_id, status):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE items
        SET status = ?
        WHERE id = ?
    """, (status, report_id))

    conn.commit()
    conn.close()


def get_admin_count():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM admins")
    count = cursor.fetchone()[0]

    conn.close()

    return count


# ==================================================
# NAVIGATION
# ==================================================

def go_to_page(page):

    st.session_state.page = page
    st.session_state.navigation_choice = page


def sync_navigation():

    st.session_state.page = st.session_state.navigation_choice


def student_logout():

    st.session_state.logged_in = False
    st.session_state.user_email = ""
    st.session_state.user_name = ""
    st.session_state.page = "Dashboard"
    st.session_state.navigation_choice = "Dashboard"


def admin_logout():

    st.session_state.admin_logged_in = False
    st.session_state.admin_username = ""
    st.session_state.ai_matches = None


# ==================================================
# HEADER
# ==================================================

def show_header():

    st.markdown("""
    <div style="
        background:linear-gradient(120deg,#17345f,#347fc4);
        padding:35px;
        border-radius:15px;
        color:white;
        text-align:center;
        margin-bottom:25px;
    ">
        <h1 style="font-size:42px;">🎓 CAMPUS FIND</h1>
        <h3>College Lost and Found Management System</h3>
        <p>
            Lost something? Found something?
            Find your belongings through Campus Find.
        </p>
    </div>
    """, unsafe_allow_html=True)


# ==================================================
# STUDENT AUTHENTICATION
# ==================================================

def authentication_page():

    st.title("Welcome to Campus Find")

    create_tab, login_tab = st.tabs(
        ["Create Account", "Login"]
    )

    with create_tab:

        st.subheader("Create Your Account")

        with st.form("student_register_form"):

            name = st.text_input("Full Name")
            email = st.text_input("Email Address")
            password = st.text_input("Password", type="password")
            confirm_password = st.text_input(
                "Confirm Password",
                type="password"
            )

            submit = st.form_submit_button(
                "Create Account",
                use_container_width=True
            )

            if submit:

                if not name.strip() or not email.strip() or not password:
                    st.error("Please fill all fields.")

                elif password != confirm_password:
                    st.error("Passwords do not match.")

                elif len(password) < 6:
                    st.error("Password must contain at least 6 characters.")

                else:

                    success, message = register_user(
                        name.strip(),
                        email.strip(),
                        password
                    )

                    if success:
                        st.success(
                            "Account created successfully! Please login."
                        )
                    else:
                        st.error(message)

    with login_tab:

        st.subheader("Login to Your Account")

        with st.form("student_login_form"):

            email = st.text_input("Email Address")
            password = st.text_input("Password", type="password")

            submit = st.form_submit_button(
                "Login",
                use_container_width=True
            )

            if submit:

                if not email.strip() or not password:
                    st.error("Enter email and password.")

                else:

                    success, user = login_user(
                        email.strip(),
                        password
                    )

                    if success:

                        st.session_state.logged_in = True
                        st.session_state.user_email = user["email"]
                        st.session_state.user_name = user["name"]

                        st.session_state.page = "Dashboard"
                        st.session_state.navigation_choice = "Dashboard"

                        st.rerun()

                    else:
                        st.error("Invalid email or password.")


# ==================================================
# ADMIN AUTHENTICATION
# ==================================================

def admin_authentication_page():

    st.title("Admin Portal")

    login_tab, setup_tab = st.tabs(
        ["Admin Login", "Initial Admin Setup"]
    )

    with login_tab:

        with st.form("admin_login_form"):

            username = st.text_input("Admin Username")
            password = st.text_input(
                "Admin Password",
                type="password"
            )

            submit = st.form_submit_button("Admin Login")

            if submit:

                if admin_login(username, password):

                    st.session_state.admin_logged_in = True
                    st.session_state.admin_username = username

                    st.rerun()

                else:
                    st.error("Invalid admin username or password.")

    if get_admin_count() == 0:

        with setup_tab:

            st.warning("Create the first administrator account.")

            with st.form("admin_setup_form"):

                username = st.text_input("Create Username")
                password = st.text_input(
                    "Create Password",
                    type="password"
                )
                confirm = st.text_input(
                    "Confirm Password",
                    type="password"
                )

                submit = st.form_submit_button("Create Admin")

                if submit:

                    if not username.strip() or not password:
                        st.error("Please fill all fields.")

                    elif len(password) < 8:
                        st.error("Admin password must contain at least 8 characters.")

                    elif password != confirm:
                        st.error("Passwords do not match.")

                    else:

                        success, message = create_admin(
                            username,
                            password
                        )

                        if success:
                            st.success(
                                "Admin created successfully! Please login."
                            )
                        else:
                            st.error(message)

    else:

        st.info(
            "Initial Admin Setup is closed because an admin already exists."
        )


# ==================================================
# STUDENT SIDEBAR
# ==================================================

def show_sidebar():

    st.sidebar.title("🎓 College Portal")

    st.sidebar.markdown(
        f"Welcome: [{st.session_state.user_email}]"
        f"(mailto:{st.session_state.user_email})"
    )

    st.sidebar.radio(
        "Navigation",
        [
            "Dashboard",
            "Report Lost Item",
            "Report Found Item",
            "Search Items",
            "My Reports"
        ],
        key="navigation_choice",
        on_change=sync_navigation
    )

    st.sidebar.button(
        "Logout",
        on_click=student_logout
    )


# ==================================================
# STUDENT DASHBOARD
# ==================================================

def dashboard():

    st.title("Student Dashboard")

    st.write(
        "Welcome to your College Lost and Found Portal!"
    )

    col1, col2 = st.columns(2)

    with col1:

        st.markdown("""
        <div class="dashboard-card">
            <h2>🔍 Lost an Item?</h2>
            <p>Report an item that you lost on campus.</p>
        </div>
        """, unsafe_allow_html=True)

        st.button(
            "Report Lost Item",
            on_click=go_to_page,
            args=("Report Lost Item",),
            key="dashboard_lost_button"
        )

    with col2:

        st.markdown("""
        <div class="dashboard-card">
            <h2>📦 Found an Item?</h2>
            <p>Report an item that you found on campus.</p>
        </div>
        """, unsafe_allow_html=True)

        st.button(
            "Report Found Item",
            on_click=go_to_page,
            args=("Report Found Item",),
            key="dashboard_found_button"
        )

    st.divider()

    st.subheader("Available Features")

    reports = get_reports()

    lost_count = sum(
        1 for item in reports
        if item["item_type"] == "Lost"
    )

    found_count = sum(
        1 for item in reports
        if item["item_type"] == "Found"
    )

    total_count = len(reports)

    c1, c2, c3 = st.columns(3)

    c1.metric("Lost Reports", lost_count)
    c2.metric("Found Reports", found_count)
    c3.metric("Total Reports", total_count)


# ==================================================
# REPORT LOST / FOUND FORM
# ==================================================

def report_form(item_type):

    st.title(f"Report {item_type} Item")

    with st.form(f"{item_type}_report_form"):

        item_name = st.text_input("Item Name")

        category = st.selectbox(
            "Category",
            [
                "Electronics",
                "Books",
                "ID Card",
                "Clothing",
                "Accessories",
                "Other"
            ]
        )

        description = st.text_area("Item Description")
        location = st.text_input("Location in College")

        item_date = st.date_input(
            "Date",
            value=date.today()
        )

        uploaded_image = st.file_uploader(
            "Upload Item Image (Optional)",
            type=["jpg", "jpeg", "png"]
        )

        submit = st.form_submit_button(
            f"Submit {item_type} Report"
        )

        if submit:

            if not item_name.strip() or not location.strip():
                st.error("Item name and location are required.")

            else:

                image_data = (
                    uploaded_image.getvalue()
                    if uploaded_image else None
                )

                save_report(
                    item_type,
                    item_name.strip(),
                    category,
                    description,
                    location.strip(),
                    item_date,
                    image_data
                )

                st.success(
                    f"{item_type} report submitted! "
                    "Waiting for admin approval."
                )

                st.rerun()


# ==================================================
# TOTAL REPORTS
# ==================================================

def total_reports_page():

    st.title("Total Reports")

    reports = get_reports()

    lost = [
        item for item in reports
        if item["item_type"] == "Lost"
    ]

    found = [
        item for item in reports
        if item["item_type"] == "Found"
    ]

    pending = [
        item for item in reports
        if item["status"] == "Pending"
    ]

    approved = [
        item for item in reports
        if item["status"] == "Approved"
    ]

    c1, c2, c3 = st.columns(3)

    c1.metric("Total Reports", len(reports))
    c2.metric("Lost Reports", len(lost))
    c3.metric("Found Reports", len(found))

    c4, c5 = st.columns(2)

    c4.metric("Pending Reports", len(pending))
    c5.metric("Approved Reports", len(approved))

    st.divider()

    st.subheader("Recent Reports")

    if not reports:
        st.info("No reports available.")
        return

    for item in reports:

        with st.container(border=True):

            st.subheader(item["item_name"])

            st.write("Type:", item["item_type"])
            st.write("Location:", item["location"])
            st.write("Date:", item["item_date"])

            if item["status"] == "Approved":
                st.success("Approved")

            elif item["status"] == "Rejected":
                st.error("Rejected")

            else:
                st.warning("Pending")


# ==================================================
# SEARCH ITEMS
# ==================================================

def search_items():

    st.title("Search Items")

    search_name = st.text_input("Search by Item Name")

    item_type = st.selectbox(
        "Select Item Type",
        ["All", "Lost", "Found"]
    )

    reports = get_reports()
    filtered = []

    for item in reports:

        name_match = (
            search_name.lower() in item["item_name"].lower()
        )

        type_match = (
            item_type == "All"
            or item["item_type"] == item_type
        )

        approved = item["status"] == "Approved"

        if name_match and type_match and approved:
            filtered.append(item)

    if not filtered:
        st.info("No approved matching items found.")

    for item in filtered:

        with st.container(border=True):

            st.subheader(item["item_name"])

            st.write("Type:", item["item_type"])
            st.write("Category:", item["category"])
            st.write("Description:", item["description"])
            st.write("Location:", item["location"])
            st.write("Date:", item["item_date"])

            if item["image"]:
                st.image(item["image"], width=200)


# ==================================================
# MY REPORTS
# ==================================================

def my_reports():

    st.title("My Reports")

    reports = get_reports()

    user_reports = [
        item for item in reports
        if item["user_email"] == st.session_state.user_email
    ]

    if not user_reports:
        st.info("You have not submitted any reports yet.")
        return

    for item in user_reports:

        with st.container(border=True):

            st.subheader(item["item_name"])

            st.write("Type:", item["item_type"])
            st.write("Category:", item["category"])
            st.write("Description:", item["description"])
            st.write("Location:", item["location"])
            st.write("Date:", item["item_date"])

            if item["status"] == "Approved":
                st.success("Status: Approved")

            elif item["status"] == "Rejected":
                st.error("Status: Rejected")

            else:
                st.warning("Status: Pending")

            if item["image"]:
                st.image(item["image"], width=200)


# ==================================================
# ADMIN REPORT DISPLAY FUNCTION
# ==================================================

def display_admin_report(item, key_prefix):

    with st.container(border=True):

        st.write("Report ID:", item["id"])
        st.subheader(item["item_name"])

        st.write("Student:", item["user_email"])
        st.write("Type:", item["item_type"])
        st.write("Category:", item["category"])
        st.write("Description:", item["description"])
        st.write("Location:", item["location"])
        st.write("Date:", item["item_date"])

        if item["image"]:
            st.image(item["image"], width=180)

        if item["status"] == "Approved":
            st.success("Status: Approved")

        elif item["status"] == "Rejected":
            st.error("Status: Rejected")

        else:
            st.warning("Status: Pending")

        col1, col2, col3 = st.columns(3)

        with col1:

            if st.button(
                "Approve",
                key=f"{key_prefix}_approve_{item['id']}"
            ):

                update_report_status(
                    item["id"],
                    "Approved"
                )

                st.session_state["ai_matches"] = None
                st.rerun()

        with col2:

            if st.button(
                "Reject",
                key=f"{key_prefix}_reject_{item['id']}"
            ):

                update_report_status(
                    item["id"],
                    "Rejected"
                )

                st.session_state["ai_matches"] = None
                st.rerun()

        with col3:

            if st.button(
                "Delete",
                key=f"{key_prefix}_delete_{item['id']}"
            ):

                st.session_state[
                    f"{key_prefix}_confirm_delete_{item['id']}"
                ] = True

        if st.session_state.get(
            f"{key_prefix}_confirm_delete_{item['id']}",
            False
        ):

            st.warning(
                "Are you sure you want to delete this report?"
            )

            yes_col, no_col = st.columns(2)

            with yes_col:

                if st.button(
                    "Yes, Delete",
                    key=f"{key_prefix}_yes_delete_{item['id']}"
                ):

                    if delete_report(item["id"]):

                        st.session_state.pop(
                            f"{key_prefix}_confirm_delete_{item['id']}",
                            None
                        )

                        st.session_state["ai_matches"] = None
                        st.rerun()

            with no_col:

                if st.button(
                    "Cancel",
                    key=f"{key_prefix}_cancel_delete_{item['id']}"
                ):

                    st.session_state.pop(
                        f"{key_prefix}_confirm_delete_{item['id']}",
                        None
                    )

                    st.rerun()


# ==================================================
# ADMIN DASHBOARD
# ==================================================

def admin_dashboard():

    st.title("Admin Dashboard")

    st.write(
        f"Welcome Admin: {st.session_state.admin_username}"
    )

    reports = get_reports()
    students = get_all_students()

    lost = [
        item for item in reports
        if item["item_type"] == "Lost"
    ]

    found = [
        item for item in reports
        if item["item_type"] == "Found"
    ]

    pending = [
        item for item in reports
        if item["status"] == "Pending"
    ]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Students", len(students))
    c2.metric("Lost Reports", len(lost))
    c3.metric("Found Reports", len(found))
    c4.metric("Pending Reports", len(pending))

    st.divider()

    students_tab, lost_tab, found_tab, pending_tab, ai_tab = st.tabs(
        [
            "Students",
            "Lost Items",
            "Found Items",
            "Pending Reports",
            "AI Matches"
        ]
    )

    # STUDENTS

    with students_tab:

        st.subheader("Registered Students")

        if students:

            st.dataframe(
                [
                    {
                        "ID": student["id"],
                        "Name": student["name"],
                        "Email": student["email"],
                        "Registered": student["created_at"]
                    }
                    for student in students
                ],
                use_container_width=True
            )

        else:
            st.info("No students registered yet.")

    # LOST ITEMS

    with lost_tab:

        st.subheader("All Lost Reports")

        if not lost:
            st.info("No lost reports.")

        for item in lost:
            display_admin_report(item, "lost")

    # FOUND ITEMS

    with found_tab:

        st.subheader("All Found Reports")

        if not found:
            st.info("No found reports.")

        for item in found:
            display_admin_report(item, "found")

    # PENDING REPORTS

    with pending_tab:

        st.subheader("Reports Waiting for Approval")

        if not pending:
            st.success("No pending reports.")

        for item in pending:
            display_admin_report(item, "pending")

    # AI MATCHES

    with ai_tab:

        st.subheader("AI Lost & Found Matching")

        st.write(
            "AI compares admin-approved Lost and Found reports "
            "using text and image similarity."
        )

        st.info(
            "Approve reports first, then click Run AI Matching."
        )

        if st.button(
            "Run AI Matching",
            key="run_ai_matching"
        ):

            try:

                matches = find_matching_items()
                st.session_state["ai_matches"] = matches

            except Exception as error:

                st.error(f"AI matching error: {error}")
                st.session_state["ai_matches"] = None

        matches = st.session_state.get("ai_matches")

        if matches is None:

            st.info(
                "Click Run AI Matching to find possible matches."
            )

        elif not matches:

            st.warning("No possible matches found.")

        else:

            st.success(
                f"{len(matches)} possible matches found!"
            )

            for index, match in enumerate(matches):

                with st.container(border=True):

                    st.subheader(
                        f"Possible Match {index + 1}"
                    )

                    col1, col2 = st.columns(2)

                    with col1:

                        st.write(
                            "Lost Item:",
                            match["lost_item"]
                        )

                        st.write(
                            "Lost Report ID:",
                            match["lost_id"]
                        )

                    with col2:

                        st.write(
                            "Found Item:",
                            match["found_item"]
                        )

                        st.write(
                            "Found Report ID:",
                            match["found_id"]
                        )

                    st.divider()

                    st.write("Text Similarity")

                    st.progress(
                        min(max(match["text_score"] / 100, 0), 1)
                    )

                    st.write(f'{match["text_score"]}%')

                    st.write("Image Similarity")

                    if match["image_score"] is not None:

                        st.progress(
                            min(max(match["image_score"] / 100, 0), 1)
                        )

                        st.write(
                            f'{match["image_score"]}%'
                        )

                    else:

                        st.info(
                            "Image unavailable for one or both reports."
                        )

                    st.divider()

                    st.metric(
                        "Overall Similarity",
                        f'{match["match_score"]}%'
                    )

                    st.write(
                        "Owner Email:",
                        match["owner_email"]
                    )

                    st.warning(
                        "Similarity is only a suggestion. "
                        "Admin must verify the item before confirming."
                    )

                    lost_id = match["lost_id"]
                    found_id = match["found_id"]

                    if notification_already_sent(lost_id, found_id):

                        st.success(
                            "Email notification was already sent "
                            "for this match."
                        )

                    else:

                        st.write(
                            "Verify this possible match before "
                            "sending an email to the student."
                        )

                        if st.button(
                            "Confirm Match & Send Email",
                            key=f"confirm_match_{lost_id}_{found_id}"
                        ):

                            found_report = get_report_by_id(found_id)

                            if found_report is None:

                                st.error(
                                    "Found report could not be located."
                                )

                            elif found_report["status"] != "Approved":

                                st.error(
                                    "The found report is not approved."
                                )

                            else:

                                success, message = send_match_email(
                                    match["owner_email"],
                                    match["lost_item"],
                                    match["found_item"],
                                    found_report["location"]
                                )

                                if success:

                                    save_notification(
                                        lost_id,
                                        found_id
                                    )

                                    st.success(
                                        "Match confirmed! "
                                        "Email notification sent successfully."
                                    )

                                    st.rerun()

                                else:

                                    st.error(
                                        f"Email sending failed: {message}"
                                    )


# ==================================================
# MAIN APPLICATION
# ==================================================

if st.session_state.admin_logged_in:

    st.sidebar.title("Admin Portal")

    st.sidebar.write(
        st.session_state.admin_username
    )

    st.sidebar.divider()

    st.sidebar.button(
        "Admin Logout",
        use_container_width=True,
        on_click=admin_logout
    )

    admin_dashboard()


elif not st.session_state.logged_in:

    show_header()

    choice = st.radio(
        "Select Portal",
        ["Student Login", "Admin Login"],
        horizontal=True
    )

    if choice == "Student Login":
        authentication_page()

    else:
        admin_authentication_page()


else:

    show_sidebar()

    page = st.session_state.page

    if page == "Dashboard":
        dashboard()

    elif page == "Report Lost Item":
        report_form("Lost")

    elif page == "Report Found Item":
        report_form("Found")

    elif page == "Total Reports":
        total_reports_page()

    elif page == "Search Items":
        search_items()

    elif page == "My Reports":
        my_reports()