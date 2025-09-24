from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import pandas as pd
import os

orders_bp = Blueprint("orders", __name__, template_folder="../templates/orders")

# -------------------- Excel file paths -------------------- #
ORDERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/orders.xlsx")
PRODUCTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/products.xlsx")
USERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/users.xlsx")

# -------------------- Ensure Excel files exist -------------------- #
for file_path, columns in [
    (ORDERS_FILE, ["OrderID", "UserID", "ProductID", "Quantity", "OrderDate"]),
    (PRODUCTS_FILE, ["ProductID", "Name", "Price", "Stock", "SellerID"]),
    (USERS_FILE, ["UserID", "Name", "Email", "Role"])
]:
    if not os.path.exists(os.path.dirname(file_path)):
        os.makedirs(os.path.dirname(file_path))
    if not os.path.exists(file_path):
        pd.DataFrame(columns=columns).to_excel(file_path, index=False, engine="openpyxl")

# -------------------- Utility functions -------------------- #
def load_orders():
    if not os.path.exists(ORDERS_FILE) or os.path.getsize(ORDERS_FILE) == 0:
        return pd.DataFrame(columns=["OrderID", "UserID", "ProductID", "Quantity", "OrderDate"])
    return pd.read_excel(ORDERS_FILE, engine="openpyxl")

def save_orders(df):
    df.to_excel(ORDERS_FILE, index=False, engine="openpyxl")

def load_products():
    if not os.path.exists(PRODUCTS_FILE) or os.path.getsize(PRODUCTS_FILE) == 0:
        return pd.DataFrame(columns=["ProductID", "Name", "Price", "Stock", "SellerID"])
    return pd.read_excel(PRODUCTS_FILE, engine="openpyxl")

def load_users():
    if not os.path.exists(USERS_FILE) or os.path.getsize(USERS_FILE) == 0:
        return pd.DataFrame(columns=["UserID", "Name", "Email", "Role"])
    return pd.read_excel(USERS_FILE, engine="openpyxl")

# -------------------- Routes -------------------- #
@orders_bp.route("/details")
def details():
    if "user" not in session:
        flash("Please login to view your orders.", "warning")
        return redirect(url_for("users.login"))

    current_user = session["user"]
    orders_df = load_orders()
    products_df = load_products()
    users_df = load_users()

    # ------------------ Filter orders based on role ------------------ #
    if current_user["role"] == "Customer":
        orders_df = orders_df[orders_df["UserID"] == current_user["id"]]
    elif current_user["role"] == "Seller":
        product_ids = products_df[products_df["SellerID"] == current_user["id"]]["ProductID"]
        orders_df = orders_df[orders_df["ProductID"].isin(product_ids)]
    # Admin sees all orders

    # ------------------ Merge product names ------------------ #
    merged = orders_df.merge(
        products_df.rename(columns={"ProductID": "ProductID", "Name": "ProductName"}),
        on="ProductID",
        how="left"
    )

    # ------------------ Merge customer names ------------------ #
    merged = merged.merge(
        users_df.rename(columns={"UserID": "UserID", "Name": "CustomerName"}),
        on="UserID",
        how="left"
    )

    orders_list = merged.to_dict(orient="records")
    return render_template("orders/details.html", orders=orders_list, role=current_user["role"])

# -------------------- Delete order -------------------- #
@orders_bp.route("/delete/<int:order_id>")
def delete_order(order_id):
    if "user" not in session:
        flash("Please login first.", "warning")
        return redirect(url_for("users.login"))

    current_user = session["user"]
    orders_df = load_orders()
    products_df = load_products()

    order = orders_df[orders_df["OrderID"] == order_id]
    if order.empty:
        flash("Order not found.", "danger")
        return redirect(url_for("orders.details"))

    # Permission check
    if current_user["role"] == "Seller":
        product_id = order.iloc[0]["ProductID"]
        product = products_df[products_df["ProductID"] == product_id]
        if product.empty or product.iloc[0]["SellerID"] != current_user["id"]:
            flash("You don't have permission to delete this order.", "danger")
            return redirect(url_for("orders.details"))

    orders_df = orders_df[orders_df["OrderID"] != order_id]
    save_orders(orders_df)
    flash("Order deleted successfully.", "success")
    return redirect(url_for("orders.details"))

# -------------------- Edit order -------------------- #
@orders_bp.route("/edit/<int:order_id>", methods=["GET","POST"])
def edit_order(order_id):
    if "user" not in session:
        flash("Please login first.", "warning")
        return redirect(url_for("users.login"))

    current_user = session["user"]
    orders_df = load_orders()
    products_df = load_products()
    users_df = load_users()

    order = orders_df[orders_df["OrderID"] == order_id]
    if order.empty:
        flash("Order not found.", "danger")
        return redirect(url_for("orders.details"))

    # Permission check for seller
    if current_user["role"] == "Seller":
        product_id = order.iloc[0]["ProductID"]
        product = products_df[products_df["ProductID"] == product_id]
        if product.empty or product.iloc[0]["SellerID"] != current_user["id"]:
            flash("You don't have permission to edit this order.", "danger")
            return redirect(url_for("orders.details"))

    if request.method == "POST":
        try:
            quantity = int(request.form["quantity"])
            product_id = order.iloc[0]["ProductID"]
            stock = products_df[products_df["ProductID"] == product_id]["Stock"].values[0]
            if quantity > stock:
                flash(f"Cannot set quantity greater than stock ({stock})", "danger")
                return redirect(url_for("orders.edit_order", order_id=order_id))

            orders_df.loc[orders_df["OrderID"] == order_id, "Quantity"] = quantity
            save_orders(orders_df)
            flash("Order updated successfully.", "success")
            return redirect(url_for("orders.details"))
        except Exception as e:
            flash(f"Error updating order: {str(e)}", "danger")

    # Pass customers and products to template for dropdowns
    customers = users_df[users_df["Role"] == "Customer"].to_dict(orient="records")
    products = products_df.to_dict(orient="records")

    return render_template(
        "orders/edit.html",
        order=order.iloc[0].to_dict(),
        customers=customers,
        products=products
    )
