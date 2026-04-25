import streamlit as st
import mysql.connector
from mysql.connector import Error
import pandas as pd
from datetime import date, timedelta, datetime
import uuid
from decimal import Decimal # Added for Decimal type handling

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "project1",
}


def init_session_state():
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
    if "username" not in st.session_state:
        st.session_state.username = ""
    if "role" not in st.session_state:
        st.session_state.role = ""
    if "branch_id" not in st.session_state:
        st.session_state.branch_id = None
    if "login_error" not in st.session_state:
        st.session_state.login_error = ""
    if "show_add_sales" not in st.session_state:
        st.session_state.show_add_sales = False
    if "show_add_payment" not in st.session_state:
        st.session_state.show_add_payment = False
    if "show_query_display" not in st.session_state:
        st.session_state.show_query_display = False


def get_db_connection():
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if connection.is_connected():
            return connection
    except Error as err:
        st.error(f"Database connection error: {err}")
    return None


def authenticate_user(username, password):
    connection = get_db_connection()
    if not connection:
        return None

    try:
        cursor = connection.cursor(dictionary=True)
        query = "SELECT user_id, username, role, branch_id FROM user WHERE username = %s AND password = %s"
        cursor.execute(query, (username, password))
        user = cursor.fetchone()
        return user
    except Error as err:
        st.error(f"Authentication error: {err}")
        return None
    finally:
        if connection and connection.is_connected():
            connection.close()


def get_table_names():
    connection = get_db_connection()
    if not connection:
        return []

    try:
        cursor = connection.cursor()
        cursor.execute("SHOW TABLES")
        return [row[0] for row in cursor.fetchall()]
    except Error as err:
        st.error(f"Error fetching table list: {err}")
        return []
    finally:
        if connection and connection.is_connected():
            connection.close()


def get_branch_map():
    connection = get_db_connection()
    if not connection:
        return {}

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT branch_id, branch_name FROM branch")
        return {row['branch_id']: row['branch_name'] for row in cursor.fetchall()}
    except Error as err:
        st.error(f"Error loading branches: {err}")
        return {}
    finally:
        if connection and connection.is_connected():
            connection.close()


def get_product_options(branch_id=None):
    connection = get_db_connection()
    if not connection:
        return []

    try:
        cursor = connection.cursor()
        if branch_id is not None:
            cursor.execute("SELECT DISTINCT product_name FROM customer_sales WHERE branch_id = %s", (branch_id,))
        else:
            cursor.execute("SELECT DISTINCT product_name FROM customer_sales")
        return [row[0] for row in cursor.fetchall() if row[0]]
    except Error as err:
        st.error(f"Error loading products: {err}")
        return []
    finally:
        if connection and connection.is_connected():
            connection.close()


def get_status_options():
    connection = get_db_connection()
    if not connection:
        return []

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT DISTINCT status FROM customer_sales")
        return [row[0] for row in cursor.fetchall() if row[0]]
    finally:
        if connection and connection.is_connected():
            connection.close()


def fetch_customer_sales(sale_id=None, branch_id=None, branch_name=None, product_name=None, start_date=None, end_date=None, gross_sales=None, received_amount=None, pending_amount=None, mobile_number=None, name=None):
    connection = get_db_connection()
    if not connection:
        return pd.DataFrame()

    try:
        query = "SELECT * FROM customer_sales"
        filters = []
        params = []

        if sale_id is not None:
            filters.append("sale_id = %s")
            params.append(sale_id)

        if branch_id is not None:
            filters.append("branch_id = %s")
            params.append(branch_id)
        elif branch_name and branch_name != "All Branches":
            branch_map = get_branch_map()
            selected_id = next((bid for bid, name_item in branch_map.items() if name_item == branch_name), None)
            if selected_id is not None:
                filters.append("branch_id = %s")
                params.append(selected_id)

        if product_name and product_name != "All Products":
            filters.append("product_name = %s")
            params.append(product_name)

        if start_date:
            filters.append("date >= %s")
            params.append(start_date)

        if end_date:
            filters.append("date <= %s")
            params.append(end_date)

        if gross_sales is not None:
            filters.append("gross_sales = %s")
            params.append(gross_sales)

        if received_amount is not None:
            filters.append("received_amount = %s")
            params.append(received_amount)

        if pending_amount is not None:
            filters.append("pending_amount = %s")
            params.append(pending_amount)

        if mobile_number is not None:
            filters.append("mobile_number = %s")
            params.append(mobile_number)

        if name is not None:
            filters.append("customer_name = %s")
            params.append(name)

        if filters:
            query += " WHERE " + " AND ".join(filters)

        return pd.read_sql(query, connection, params=params)
    except Error as err:
        st.error(f"Error fetching customer sales: {err}")
        return pd.DataFrame()
    finally:
        if connection and connection.is_connected():
            connection.close()


def insert_customer_sale(branch_id, product_name, sale_date, gross_sales, mobile_number, customer_name=None, status=None):
    connection = get_db_connection()
    if not connection:
        return False

    try:
        cursor = connection.cursor()
        # Removed sale_id and pending_amount from INSERT statement to allow AUTO_INCREMENT and GENERATED ALWAYS
        query = "INSERT INTO customer_sales (branch_id, product_name, date, gross_sales, received_amount, mobile_number, customer_name, status) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
        cursor.execute(query, (branch_id, product_name, sale_date, gross_sales, 0, mobile_number, customer_name, status))
        connection.commit()
        return True
    except Error as err:
        st.error(f"Error inserting sale: {err}")
        return False
    finally:
        if connection and connection.is_connected():
            connection.close()


def get_pending_sales(branch_id=None):
    connection = get_db_connection()
    if not connection:
        return []

    try:
        cursor = connection.cursor(dictionary=True)
        if branch_id is not None:
            cursor.execute("SELECT sale_id, customer_name, mobile_number, gross_sales, received_amount, pending_amount FROM customer_sales WHERE pending_amount > 0 AND branch_id = %s", (branch_id,))
        else:
            cursor.execute("SELECT sale_id, customer_name, mobile_number, gross_sales, received_amount, pending_amount FROM customer_sales WHERE pending_amount > 0")
        return cursor.fetchall()
    except Error as err:
        st.error(f"Error fetching pending sales: {err}")
        return []
    finally:
        if connection and connection.is_connected():
            connection.close()


def get_payment_methods():
    return ["Cash", "Check", "Bank Transfer", "Online Payment", "Card"]


def insert_payment(sale_id, payment_method, amount_paid):
    connection = get_db_connection()
    if not connection:
        return False

    try:
        cursor = connection.cursor()

        # Get current sale details
        cursor.execute("SELECT received_amount, pending_amount FROM customer_sales WHERE sale_id = %s", (sale_id,))
        sale = cursor.fetchone()

        if not sale:
            st.error("Sale not found.")
            return False

        current_received = sale[0]
        current_pending = sale[1]

        # Validate payment amount
        # Convert current_pending to float for comparison with amount_paid (float from number_input)
        # Or, convert amount_paid to Decimal for comparison with current_pending (Decimal from DB)
        # Prefer converting amount_paid to Decimal to maintain precision with financial data.
        if Decimal(str(amount_paid)) > current_pending:
            st.error(f"Payment amount cannot exceed pending amount of ₹{current_pending:,.2f}")
            return False

        # Convert amount_paid (float) to Decimal to ensure type compatibility
        # It's important to convert float to string first to avoid floating point inaccuracies
        amount_paid_decimal = Decimal(str(amount_paid))
        new_received = current_received + amount_paid_decimal
        new_pending = current_pending - amount_paid_decimal

        # Insert payment record (payment_id is AUTO_INCREMENT, so don't provide it)
        payment_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("INSERT INTO payment_splits (sale_id, payment_method, amount_paid, payment_date) VALUES (%s, %s, %s, %s)",
                      (sale_id, payment_method, amount_paid_decimal, payment_date))

        # Update customer_sales table
        cursor.execute("UPDATE customer_sales SET received_amount = %s, pending_amount = %s WHERE sale_id = %s",
                      (new_received, new_pending, sale_id))

        connection.commit()
        return True
    except Error as err:
        st.error(f"Error inserting payment: {err}")
        return False
    finally:
        if connection and connection.is_connected():
            connection.close()


def fetch_payment_splits(sale_id=None, branch_id=None):
    connection = get_db_connection()
    if not connection:
        return pd.DataFrame()

    try:
        if sale_id:
            query = "SELECT * FROM payment_splits WHERE sale_id = %s ORDER BY payment_date DESC"
            return pd.read_sql(query, connection, params=(sale_id,))
        elif branch_id: # Added for filtering payments by branch
            # Join with customer_sales to filter by branch_id
            query = "SELECT ps.* FROM payment_splits ps JOIN customer_sales cs ON ps.sale_id = cs.sale_id WHERE cs.branch_id = %s ORDER BY ps.payment_date DESC"
            return pd.read_sql(query, connection, params=(branch_id,))
        else:
            query = "SELECT * FROM payment_splits ORDER BY payment_date DESC"
            return pd.read_sql(query, connection)
    except Error as err:
        st.error(f"Error fetching payment splits: {err}")
        return pd.DataFrame()
    finally:
        if connection and connection.is_connected():
            connection.close()


def execute_query_and_display(query):
    connection = get_db_connection()
    if connection:
        try:
            df = pd.read_sql(query, connection)
            if not df.empty:
                st.dataframe(df)
            else:
                st.info("No records found for this query.")
        except Exception as e:
            st.error(f"Error executing query: {e}")
        finally:
            if connection.is_connected():
                connection.close()
    else:
        st.error("Could not establish database connection.")


def login_form():
    st.title("Login Page")
    st.write("Please sign in with your admin credentials.")

    username = st.text_input("Username", value=st.session_state.username)
    password = st.text_input("Password", type="password")

    if st.button("Login"):
        if not username.strip():
            st.session_state.login_error = "Enter a username."
            return

        user = authenticate_user(username.strip(), password)
        if user:
            st.session_state.logged_in = True
            st.session_state.username = user['username']
            st.session_state.role = user['role']
            st.session_state.branch_id = user['branch_id']
            st.session_state.login_error = ""
            st.rerun()

        else:
            st.session_state.login_error = "Invalid username or password."

    if st.session_state.login_error:
        st.error(st.session_state.login_error)


def logout():
    st.session_state.logged_in = False
    st.session_state.username = ""
    st.session_state.role = ""
    st.session_state.branch_id = None
    st.session_state.login_error = ""
    st.session_state.show_add_sales = False
    st.session_state.show_add_payment = False
    st.session_state.show_query_display = False
    st.rerun()


def admin_dashboard():
    st.sidebar.title("Admin")
    if st.sidebar.button("Add Sales"):
        st.session_state.show_add_sales = not st.session_state.get("show_add_sales", False)
        st.session_state.show_add_payment = False # Hide other forms
        st.session_state.show_query_display = False # Hide query display
    if st.sidebar.button("Add Payment"):
        st.session_state.show_add_payment = not st.session_state.get("show_add_payment", False)
        st.session_state.show_add_sales = False # Hide other forms
        st.session_state.show_query_display = False # Hide query display
    if st.sidebar.button("Display Query"):
        st.session_state.show_query_display = not st.session_state.get("show_query_display", False)
        st.session_state.show_add_sales = False # Hide other forms
        st.session_state.show_add_payment = False # Hide other forms
    if st.sidebar.button("Logout"):
        logout()
    st.title("Admin Dashboard")
    st.success(f"Signed in as **{st.session_state.username}** ({st.session_state.role})")
    st.write("Welcome to the admin dashboard! You can view customer sales data for your branch only.")

    branch_map = get_branch_map()
    branch_name = branch_map.get(st.session_state.branch_id, "Your Branch")

    product_options = ["All Products"] + get_product_options(st.session_state.branch_id)

    # Add New Sales Form
    if st.session_state.get("show_add_sales", False):
        st.subheader("Add New Sale")
        col_close, col_form = st.columns([1, 9])
        with col_close:
            if st.button("✕", key="admin_close_sales_form"):
                st.session_state.show_add_sales = False
                st.rerun()
        with col_form:
            st.write("") # For spacing

        with st.form("admin_add_sale_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                st.text_input("Branch ID", value=str(st.session_state.branch_id), disabled=True, key="admin_add_sale_branch_id")
                customer_name = st.text_input("Customer Name", key="admin_add_sale_name")
                mobile_number = st.text_input("Mobile Number", key="admin_add_sale_mobile")
            with col2:
                sale_date = st.date_input("Date", date.today(), key="admin_add_sale_date")
                product_name = st.text_input("Product Type ", key="admin_add_sale_product")
                gross_sales = st.number_input("Gross Sales", min_value=0.00, step=0.01, key="admin_add_sale_gross") # MODIFIED

            submitted = st.form_submit_button("Submit Sales")
            if submitted:
                if not (customer_name and mobile_number and product_name and gross_sales > 0):
                    st.error("Please fill in all sales details.")
                else:
                    if insert_customer_sale(st.session_state.branch_id, product_name, sale_date, gross_sales, mobile_number, customer_name, "OPEN"):
                        st.success("Sales record added successfully!")
                        st.session_state.show_add_sales = False # Close form on successful submission
                        st.rerun()
                    else:
                        st.error("Failed to add sale. Please check your inputs and database connection.")

    # Add Payment Form (Admin)
    if st.session_state.get("show_add_payment", False):
        st.subheader("Add Payment")
        col_close, col_form = st.columns([1, 9])
        with col_close:
            if st.button("✕", key="admin_close_payment"):
                st.session_state.show_add_payment = False
                st.rerun()
        with col_form:
            st.write("")

        pending_sales = get_pending_sales(st.session_state.branch_id)
        if not pending_sales:
            st.info("No pending sales found for payment for your branch.")
        else:
            with st.form("admin_add_payment_form", clear_on_submit=True):
                col1, col2, col3 = st.columns(3)

                with col1:
                    sale_options = [f"{s['sale_id']} - {s['customer_name']} (Pending: ₹{s['pending_amount']:.2f})" for s in pending_sales]
                    selected_sale_option = st.selectbox("Select Sale", sale_options, key="admin_payment_sale_id")
                    selected_sale_id_for_payment = selected_sale_option.split(' ')[0] if selected_sale_option else None

                    sale_details = next((s for s in pending_sales if str(s['sale_id']) == str(selected_sale_id_for_payment)), None)
                    if sale_details:
                        st.write(f"**Customer:** {sale_details['customer_name']}")
                        st.write(f"**Pending Amount:** ₹{sale_details['pending_amount']:,.2f}")

                with col2:
                    payment_methods = get_payment_methods()
                    payment_method = st.selectbox("Select Payment Method", payment_methods, key="admin_payment_method")

                with col3:
                    max_amount_to_pay = sale_details['pending_amount'] if sale_details else 0.0
                    amount_paid = st.number_input("Amount Paid", min_value=0.00, max_value=float(max_amount_to_pay), step=0.01, key="admin_amount_paid") # MODIFIED

                submitted_payment = st.form_submit_button("Complete Payment")
                if submitted_payment:
                    if selected_sale_id_for_payment and amount_paid > 0:
                        if insert_payment(selected_sale_id_for_payment, payment_method, amount_paid):
                            st.success(f"Payment of ₹{amount_paid:,.2f} recorded successfully for Sale ID: {selected_sale_id_for_payment}!")
                            st.session_state.show_add_payment = False
                            st.rerun()
                        else:
                            st.error("Failed to record payment.")
                    else:
                        st.warning("Please select a sale and enter a valid amount.")

    # Filters and Display Data (only if no form is open)
    if not st.session_state.get("show_add_sales", False) and not st.session_state.get("show_add_payment", False) and not st.session_state.get("show_query_display", False):
        st.subheader("Filters")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.selectbox("Branch", [branch_name], key="admin_branch_filter")
        with col2:
            selected_product = st.selectbox("Product", product_options, key="admin_product_filter")
        with col3:
            start_date = st.date_input("Start Date", date.today() - timedelta(days=30), key="admin_start_date_filter")
            end_date = st.date_input("End Date", date.today(), key="admin_end_date_filter")

        if start_date > end_date:
            st.error("Start date cannot be after end date.")
            return

        df = fetch_customer_sales(
            branch_id=st.session_state.branch_id,
            product_name=selected_product if selected_product != "All Products" else None,
            start_date=start_date,
            end_date=end_date,
        )

        if not df.empty:
            st.subheader("Summary Statistics")
            stat_col1, stat_col2, stat_col3 = st.columns(3)
            with stat_col1:
                st.metric("Total Sales", f"₹{df['gross_sales'].sum():,.2f}")
            with stat_col2:
                st.metric("Total Received", f"₹{df['received_amount'].sum():,.2f}")
            with stat_col3:
                st.metric("Total Pending", f"₹{df['pending_amount'].sum():,.2f}")

            st.subheader("Customer Sales Data")
            st.dataframe(df)

            st.subheader("Payment Splits")
            payment_df = fetch_payment_splits(branch_id=st.session_state.branch_id)
            if not payment_df.empty:
                st.dataframe(payment_df)
            else:
                st.info("No payments recorded yet for your branch.")
        else:
            st.info("No customer sales data found for your branch with the selected filters.")

    # New section for Query Data from Database
    if st.session_state.get("show_query_display", False):
        st.subheader("Direct Database Queries")
        query_options = {
            "Retrieve all records from the customer_sales table": "SELECT * FROM customer_sales",
            "Retrieve all records from the branches table": "SELECT * FROM branch",
            "Retrieve all records from the payment_splits table": "SELECT * FROM payment_splits",
            "Display all sales with status = 'Open'": "SELECT * FROM customer_sales WHERE status = 'OPEN'",
            "Calculate the total gross sales across all branches": "SELECT SUM(gross_sales) FROM customer_sales",
            "Calculate the total received amount across all sales": "SELECT SUM(received_amount) FROM customer_sales",
            "Calculate the total pending amount across all sales": "SELECT SUM(pending_amount) FROM customer_sales",
            "Count the total number of sales per branch": "SELECT b.branch_name, COUNT(cs.sale_id) AS total_sales FROM project1.customer_sales cs JOIN project1.branch b ON cs.branch_id = b.branch_id GROUP BY b.branch_name",
            "Retrieve sales details along with the branch name": "SELECT cs.*, b.branch_name FROM project1.customer_sales cs JOIN project1.branch b ON cs.branch_id = b.branch_id",
            "Retrieve sales details along with total payment received (using payment_splits)": "SELECT cs.*, SUM(ps.amount_paid) AS total_payment_received FROM project1.customer_sales cs LEFT JOIN project1.payment_splits ps ON cs.sale_id = ps.sale_id GROUP BY cs.sale_id",
            "Show branch-wise total gross sales (using JOIN & GROUP BY)": "SELECT b.branch_name, SUM(cs.gross_sales) AS total_gross_sales FROM project1.customer_sales cs JOIN project1.branch b ON cs.branch_id = b.branch_id GROUP BY b.branch_name",
            "Display sales along with payment method used": "SELECT cs.*, ps.payment_method FROM project1.customer_sales cs JOIN project1.payment_splits ps ON cs.sale_id = ps.sale_id",
            "Find sales where the pending amount is greater than 5000": "SELECT * FROM project1.customer_sales WHERE pending_amount > 5000",
            "Retrieve top 3 highest gross sales": "SELECT * FROM project1.customer_sales ORDER BY gross_sales DESC LIMIT 3",
            "Find the branch with highest total gross sales": "SELECT b.branch_name, SUM(cs.gross_sales) AS total_gross_sales FROM project1.customer_sales cs JOIN project1.branch b ON cs.branch_id = b.branch_id GROUP BY b.branch_name ORDER BY total_gross_sales DESC LIMIT 1"
        }

        selected_description = st.selectbox(
            "Select a query to execute:",
            list(query_options.keys()),
            key="admin_query_dropdown"
        )

        if selected_description:
            st.write(f"Executing query: **{selected_description}**")
            query_to_execute = query_options[selected_description]
            execute_query_and_display(query_to_execute)


def superadmin_dashboard():
    st.sidebar.title("SuperAdmin")
    if st.sidebar.button("Add Sales"):
        st.session_state.show_add_sales = not st.session_state.get("show_add_sales", False)
        st.session_state.show_add_payment = False # Hide other forms
        st.session_state.show_query_display = False # Hide query display
    if st.sidebar.button("Add Payment"):
        st.session_state.show_add_payment = not st.session_state.get("show_add_payment", False)
        st.session_state.show_add_sales = False # Hide other forms
        st.session_state.show_query_display = False # Hide query display
    if st.sidebar.button("Display Query"):
        st.session_state.show_query_display = not st.session_state.get("show_query_display", False)
        st.session_state.show_add_sales = False # Hide other forms
        st.session_state.show_add_payment = False # Hide other forms
    if st.sidebar.button("Logout"):
        logout()
    st.title("SuperAdmin Control Center")
    st.success(f"Signed in as **{st.session_state.username}** ({st.session_state.role})")
    st.write("You can view all customer sales data across all branches.")

    branch_map = get_branch_map()

    # Add New Sales Form
    if st.session_state.get("show_add_sales", False):
        st.subheader("Add New Sale")
        col_close, col_form = st.columns([1, 9])
        with col_close:
            if st.button("✕", key="super_close_sales_form"):
                st.session_state.show_add_sales = False
                st.rerun()
        with col_form:
            st.write("")

        with st.form("superadmin_add_sale_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                branch_options_form = list(branch_map.values())
                selected_branch_form_name = st.selectbox("Branch", branch_options_form, key="super_add_sale_branch")
                branch_id_form = next((bid for bid, name in branch_map.items() if name == selected_branch_form_name), None)
                customer_name = st.text_input("Customer Name", key="super_add_sale_name")
                mobile_number = st.text_input("Mobile Number", key="super_add_sale_mobile")
            with col2:
                sale_date = st.date_input("Date", date.today(), key="super_add_sale_date")
                product_name = st.text_input("Product Type ", key="super_add_sale_product")
                gross_sales = st.number_input("Gross Sales", min_value=0.00, step=0.01, key="super_add_sale_gross") # MODIFIED

            submitted = st.form_submit_button("Submit Sales")
            if submitted:
                if not (branch_id_form and customer_name and mobile_number and product_name and gross_sales > 0):
                    st.error("Please fill in all sales details and select a branch.")
                else:
                    if insert_customer_sale(branch_id_form, product_name, sale_date, gross_sales, mobile_number, customer_name, "OPEN"):
                        st.success("Sales record added successfully!")
                        st.session_state.show_add_sales = False
                        st.rerun()
                    else:
                        st.error("Failed to add sale. Please check your inputs and database connection.")

    # Add Payment Form (SuperAdmin)
    if st.session_state.get("show_add_payment", False):
        st.subheader("Add Payment")
        col_close, col_form = st.columns([1, 9])
        with col_close:
            if st.button("✕", key="super_close_payment"):
                st.session_state.show_add_payment = False
                st.rerun()
        with col_form:
            st.write("")

        pending_sales = get_pending_sales()
        if not pending_sales:
            st.info("No pending sales found for payment.")
        else:
            with st.form("superadmin_add_payment_form", clear_on_submit=True):
                col1, col2, col3 = st.columns(3)

                with col1:
                    sale_options = [f"{s['sale_id']} - {s['customer_name']} (Pending: ₹{s['pending_amount']:.2f})" for s in pending_sales]
                    selected_sale_option = st.selectbox("Select Sale ID", sale_options, key="super_payment_sale_id")
                    selected_sale_id = selected_sale_option.split(' ')[0] if selected_sale_option else None

                    sale_details = next((s for s in pending_sales if str(s['sale_id']) == str(selected_sale_id)), None)
                    if sale_details:
                        st.write(f"**Customer:** {sale_details['customer_name']}")
                        st.write(f"**Pending Amount:** ₹{sale_details['pending_amount']:,.2f}")

                with col2:
                    payment_methods = get_payment_methods()
                    payment_method = st.selectbox("Select Payment Method", payment_methods, key="super_payment_method")

                with col3:
                    max_amount_to_pay = sale_details['pending_amount'] if sale_details else 0.0
                    amount_paid = st.number_input("Amount Paid", min_value=0.00, max_value=float(max_amount_to_pay), step=0.01, key="super_amount_paid") # MODIFIED

                submitted = st.form_submit_button("Complete Payment")
                if submitted:
                    if selected_sale_id and amount_paid > 0:
                        if insert_payment(selected_sale_id, payment_method, amount_paid):
                            st.success(f"Payment of ₹{amount_paid:,.2f} recorded successfully for Sale ID: {selected_sale_id}!")
                            st.session_state.show_add_payment = False
                            st.rerun()
                        else:
                            st.error("Failed to record payment.")
                    else:
                        st.warning("Please select a sale and enter a valid amount.")

    # Filters and Display Data (only if no form is open)
    if not st.session_state.get("show_add_sales", False) and not st.session_state.get("show_add_payment", False) and not st.session_state.get("show_query_display", False):
        branch_options = ["All Branches"] + list(branch_map.values())

        st.subheader("Filters")
        selected_branch = st.selectbox("Branch", branch_options, key="superadmin_branch_filter")
        selected_branch_id = None
        if selected_branch != "All Branches":
            selected_branch_id = next((bid for bid, name in branch_map.items() if name == selected_branch), None)

        product_options = ["All Products"] + get_product_options(selected_branch_id)

        filter_col1, filter_col2, filter_col3 = st.columns(3)
        with filter_col1:
            selected_product = st.selectbox("Product", product_options, key="superadmin_product_filter")
        with filter_col2:
            filter_by_date = st.checkbox("Filter by date range", value=False, key="superadmin_filter_date")
        with filter_col3:
            st.write(" ")

        start_date = None
        end_date = None
        if filter_by_date:
            date_col1, date_col2 = st.columns(2)
            with date_col1:
                start_date = st.date_input("Start Date", date.today() - timedelta(days=30), key="superadmin_start_date_filter")
            with date_col2:
                end_date = st.date_input("End Date", date.today(), key="superadmin_end_date_filter")

            if start_date > end_date:
                st.error("Start date cannot be after end date.")
                return

        df = fetch_customer_sales(
            branch_name=selected_branch if selected_branch != "All Branches" else None,
            product_name=selected_product if selected_product != "All Products" else None,
            start_date=start_date,
            end_date=end_date,
        )

        if not df.empty:
            st.subheader("Summary Statistics")
            stat_col1, stat_col2, stat_col3 = st.columns(3)
            with stat_col1:
                st.metric("Total Sales", f"₹{df['gross_sales'].sum():,.2f}")
            with stat_col2:
                st.metric("Total Received", f"₹{df['received_amount'].sum():,.2f}")
            with stat_col3:
                st.metric("Total Pending", f"₹{df['pending_amount'].sum():,.2f}")

            st.subheader("All Customer Sales Data")
            st.dataframe(df)

            st.subheader("Sales by Branch")
            branch_summary = df.groupby('branch_id').agg({
                'gross_sales': 'sum',
                'received_amount': 'sum',
                'pending_amount': 'sum'
            }).reset_index()
            branch_summary['branch_name'] = branch_summary['branch_id'].map(branch_map)
            branch_summary = branch_summary[['branch_id', 'branch_name', 'gross_sales', 'received_amount', 'pending_amount']]
            st.dataframe(branch_summary)

            st.subheader("Payment Splits")
            payment_df = fetch_payment_splits()
            if not payment_df.empty:
                st.dataframe(payment_df)
            else:
                st.info("No payments recorded yet.")
        else:
            st.info("No customer sales data found with the selected filters.")

    # New section for Query Data from Database
    if st.session_state.get("show_query_display", False):
        st.subheader("Direct Database Queries")
        query_options = {
            "Retrieve all records from the customer_sales table": "SELECT * FROM customer_sales",
            "Retrieve all records from the branches table": "SELECT * FROM branch",
            "Retrieve all records from the payment_splits table": "SELECT * FROM payment_splits",
            "Display all sales with status = 'Open'": "SELECT * FROM customer_sales WHERE status = 'OPEN'",
            "Calculate the total gross sales across all branches": "SELECT SUM(gross_sales) FROM customer_sales",
            "Calculate the total received amount across all sales": "SELECT SUM(received_amount) FROM customer_sales",
            "Calculate the total pending amount across all sales": "SELECT SUM(pending_amount) FROM customer_sales",
            "Count the total number of sales per branch": "SELECT b.branch_name, COUNT(cs.sale_id) AS total_sales FROM project1.customer_sales cs JOIN project1.branch b ON cs.branch_id = b.branch_id GROUP BY b.branch_name",
            "Retrieve sales details along with the branch name": "SELECT cs.*, b.branch_name FROM project1.customer_sales cs JOIN project1.branch b ON cs.branch_id = b.branch_id",
            "Retrieve sales details along with total payment received (using payment_splits)": "SELECT cs.*, SUM(ps.amount_paid) AS total_payment_received FROM project1.customer_sales cs LEFT JOIN project1.payment_splits ps ON cs.sale_id = ps.sale_id GROUP BY cs.sale_id",
            "Show branch-wise total gross sales (using JOIN & GROUP BY)": "SELECT b.branch_name, SUM(cs.gross_sales) AS total_gross_sales FROM project1.customer_sales cs JOIN project1.branch b ON cs.branch_id = b.branch_id GROUP BY b.branch_name",
            "Display sales along with payment method used": "SELECT cs.*, ps.payment_method FROM project1.customer_sales cs JOIN project1.payment_splits ps ON cs.sale_id = ps.sale_id",
            "Find sales where the pending amount is greater than 5000": "SELECT * FROM project1.customer_sales WHERE pending_amount > 5000",
            "Retrieve top 3 highest gross sales": "SELECT * FROM project1.customer_sales ORDER BY gross_sales DESC LIMIT 3",
            "Find the branch with highest total gross sales": "SELECT b.branch_name, SUM(cs.gross_sales) AS total_gross_sales FROM project1.customer_sales cs JOIN project1.branch b ON cs.branch_id = b.branch_id GROUP BY b.branch_name ORDER BY total_gross_sales DESC LIMIT 1"
        }

        selected_description = st.selectbox(
            "Select a query to execute:",
            list(query_options.keys()),
            key="superadmin_query_dropdown"
        )

        if selected_description:
            st.write(f"Executing query: **{selected_description}**")
            query_to_execute = query_options[selected_description]
            execute_query_and_display(query_to_execute)


def main():
    init_session_state()

    if st.session_state.logged_in:
        if st.session_state.role == "SUPERADMIN":
            superadmin_dashboard()
        else:
            admin_dashboard()
    else:
        login_form()


if __name__ == "__main__":
    main()