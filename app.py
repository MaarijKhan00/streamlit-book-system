import streamlit as st
import mysql.connector
import pandas as pd
from urllib.parse import urlparse
import numpy as np

# ================= PAGE CONFIG =================
st.set_page_config(page_title="📚 Book Center System", layout="wide")

# ================= DATABASE (RAILWAY READY) =================
def get_conn():
    try:
        url = st.secrets["mysql://root:vMwROQKsBFjqJAETPGsbaYOkgXevuzGS@trolley.proxy.rlwy.net:21939/railway"]
        result = urlparse(url)

        conn = mysql.connector.connect(
            host=trolley.proxy.rlwy.net,
            user=root,
            password=vMwROQKsBFjqJAETPGsbaYOkgXevuzGS,
            database="railway",
            port=21939,
            connection_timeout=10
        )
        return conn

    except Exception as e:
        st.error(f"❌ Database connection failed: {e}")
        st.stop()


# ================= SAFE HELPERS =================
def safe_int(x):
    try:
        return int(x)
    except:
        return 0


def safe_float(x):
    try:
        return float(x)
    except:
        return 0.0


def clean_id(x):
    try:
        if x is None:
            return 0
        if isinstance(x, (np.integer, np.int64)):
            return int(x)
        if pd.isna(x):
            return 0
        return int(x)
    except:
        return 0


# ================= CACHED LOADERS =================
@st.cache_data(ttl=10)
def load_books():
    conn = get_conn()
    df = pd.read_sql("SELECT * FROM books", conn)
    conn.close()
    return df


@st.cache_data(ttl=10)
def load_users():
    conn = get_conn()
    df = pd.read_sql("SELECT * FROM users", conn)
    conn.close()
    return df


# ================= LOGIN =================
def login(username, password):
    conn = get_conn()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT * FROM users
        WHERE username=%s AND password=%s
    """, (username, password))

    user = cur.fetchone()
    conn.close()
    return user


# ================= SESSION =================
if "user" not in st.session_state:
    st.session_state.user = None


# ================= LOGIN PAGE =================
if st.session_state.user is None:

    st.title("📚 Book Center Login")

    username = st.text_input("Username")
    password = st.text_input("Password", type="password")

    if st.button("Login"):
        user = login(username, password)

        if user:
            st.session_state.user = user
            st.success("Login Successful")
            st.rerun()
        else:
            st.error("Invalid Credentials")


# ================= MAIN APP =================
else:

    user = st.session_state.user
    role = user["role"]

    st.sidebar.title("User Panel")
    st.sidebar.write(user["full_name"])
    st.sidebar.write(role)

    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.rerun()

    st.title(f"📊 Dashboard - {role}")

    # ================= ADMIN =================
    if role == "Admin":

        menu = st.selectbox("Admin Menu",
                            ["Books", "Edit Books", "Users", "Add User", "Sales"])

        books = load_books()
        users = load_users()

        conn = get_conn()
        supervisors = pd.read_sql("""
            SELECT user_id, full_name
            FROM users
            WHERE role='Supervisor'
        """, conn)
        conn.close()

        # ========== BOOKS ==========
        if menu == "Books":

            st.subheader("📚 Inventory")

            if books.empty:
                st.warning("No books available")
            else:
                st.dataframe(books, use_container_width=True)

            st.markdown("### ➕ Add Book")

            b1 = st.text_input("Book Name")
            b2 = st.text_input("Author")
            b3 = st.text_input("Category")
            b4 = st.number_input("Price", min_value=0.0)
            b5 = st.number_input("Stock", min_value=0)

            if st.button("Add Book"):

                conn = get_conn()
                cur = conn.cursor()

                cur.execute("""
                    INSERT INTO books
                    (book_name, author_name, category, price, stock_quantity, added_by)
                    VALUES (%s,%s,%s,%s,%s,%s)
                """, (b1, b2, b3, b4, b5, clean_id(user["user_id"])))

                conn.commit()
                conn.close()

                st.success("Book Added")
                st.rerun()

        # ========== EDIT ==========
        elif menu == "Edit Books":

            st.subheader("✏️ Manage Books")

            if not books.empty:

                book_name = st.selectbox("Select Book", books["book_name"])
                selected = books[books["book_name"] == book_name].iloc[0]

                col1, col2 = st.columns(2)

                new_price = col1.number_input("Price", value=float(selected["price"]))
                new_stock = col2.number_input("Stock", value=int(selected["stock_quantity"]))
                new_category = col1.text_input("Category", value=selected["category"])
                new_author = col2.text_input("Author", value=selected["author_name"])

                c1, c2 = st.columns(2)

                if c1.button("Update Book"):

                    conn = get_conn()
                    cur = conn.cursor()

                    cur.execute("""
                        UPDATE books
                        SET price=%s,
                            stock_quantity=%s,
                            category=%s,
                            author_name=%s
                        WHERE book_id=%s
                    """, (
                        safe_float(new_price),
                        safe_int(new_stock),
                        new_category,
                        new_author,
                        clean_id(selected["book_id"])
                    ))

                    conn.commit()
                    conn.close()

                    st.success("Book Updated")
                    st.rerun()

                if c2.button("Delete Book"):

                    conn = get_conn()
                    cur = conn.cursor()

                    book_id = clean_id(selected["book_id"])

                    cur.execute("DELETE FROM sales WHERE book_id=%s", (book_id,))
                    cur.execute("DELETE FROM books WHERE book_id=%s", (book_id,))

                    conn.commit()
                    conn.close()

                    st.success("Book Deleted")
                    st.rerun()

        # ========== USERS ==========
        elif menu == "Users":

            st.subheader("👥 Users")
            st.dataframe(users)

        # ========== ADD USER ==========
        elif menu == "Add User":

            st.subheader("➕ Add User")

            name = st.text_input("Full Name")
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            role_selected = st.selectbox("Role", ["Employee", "Supervisor"])

            supervisor_id = None

            if role_selected == "Employee" and not supervisors.empty:
                sup_name = st.selectbox("Assign Supervisor", supervisors["full_name"])
                supervisor_id = clean_id(
                    supervisors[supervisors["full_name"] == sup_name]["user_id"].values[0]
                )

            if st.button("Create User"):

                conn = get_conn()
                cur = conn.cursor()

                cur.execute("""
                    INSERT INTO users (full_name, username, password, role)
                    VALUES (%s,%s,%s,%s)
                """, (name, username, password, role_selected))

                conn.commit()
                user_id = clean_id(cur.lastrowid)

                if role_selected == "Employee" and supervisor_id:
                    cur.execute("""
                        INSERT INTO employee_supervisor (employee_id, supervisor_id)
                        VALUES (%s,%s)
                    """, (user_id, supervisor_id))

                conn.commit()
                conn.close()

                st.success("User Created")
                st.rerun()

        # ========== SALES ==========
        elif menu == "Sales":

            conn = get_conn()
            sales = pd.read_sql("""
                SELECT s.sale_id, b.book_name, c.customer_name,
                       s.quantity, s.total_amount, s.sale_date
                FROM sales s
                JOIN books b ON s.book_id=b.book_id
                JOIN customers c ON s.customer_id=c.customer_id
            """, conn)
            conn.close()

            st.dataframe(sales)


    # ================= EMPLOYEE =================
    elif role == "Employee":

        st.subheader("🛒 Sell Books")

        books = load_books()

        if not books.empty:

            book = st.selectbox("Book", books["book_name"])
            customer_name = st.text_input("Customer Name")
            qty = st.number_input("Quantity", min_value=1)

            row = books[books["book_name"] == book].iloc[0]

            book_id = clean_id(row["book_id"])
            price = safe_float(row["price"])
            stock = clean_id(row["stock_quantity"])

            total = price * qty

            st.info(f"Total: {total}")

            if st.button("Sell Book") and qty <= stock:

                conn = get_conn()
                cur = conn.cursor()

                cur.execute("""
                    SELECT customer_id FROM customers
                    WHERE customer_name=%s
                """, (customer_name,))

                res = cur.fetchone()

                if res:
                    customer_id = clean_id(res[0])
                else:
                    cur.execute("""
                        INSERT INTO customers (customer_name)
                        VALUES (%s)
                    """, (customer_name,))
                    conn.commit()
                    customer_id = clean_id(cur.lastrowid)

                cur.execute("""
                    INSERT INTO sales
                    (book_id, customer_id, quantity, total_amount, sold_by)
                    VALUES (%s,%s,%s,%s,%s)
                """, (book_id, customer_id, qty, total, clean_id(user["user_id"])))

                cur.execute("""
                    UPDATE books
                    SET stock_quantity = stock_quantity - %s
                    WHERE book_id=%s
                """, (qty, book_id))

                conn.commit()
                conn.close()

                st.success("Sale Completed")
                st.rerun()