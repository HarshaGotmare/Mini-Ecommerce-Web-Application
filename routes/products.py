from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import pandas as pd
import os
from datetime import datetime

products_bp = Blueprint("products", __name__, template_folder="../templates/products")

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/products.xlsx")
ORDERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/orders.xlsx")

# -------------------- Ensure Excel files exist -------------------- #
if not os.path.exists(DATA_FILE):
    pd.DataFrame(columns=["ProductID", "Name", "Price", "Stock", "SellerID"]).to_excel(
        DATA_FILE, index=False, engine="openpyxl"
    )

if not os.path.exists(ORDERS_FILE):
    pd.DataFrame(columns=["OrderID", "UserID", "ProductID", "Quantity", "OrderDate"]).to_excel(
        ORDERS_FILE, index=False, engine="openpyxl"
    )

# -------------------- Utility Functions -------------------- #
def load_data():
    if not os.path.exists(DATA_FILE) or os.path.getsize(DATA_FILE) == 0:
        return pd.DataFrame(columns=["ProductID", "Name", "Price", "Stock", "SellerID"])
    return pd.read_excel(DATA_FILE, engine="openpyxl")

def save_data(df):
    df.to_excel(DATA_FILE, index=False, engine="openpyxl")

def load_orders():
    if not os.path.exists(ORDERS_FILE) or os.path.getsize(ORDERS_FILE) == 0:
        return pd.DataFrame(columns=["OrderID", "UserID", "ProductID", "Quantity", "OrderDate"])
    return pd.read_excel(ORDERS_FILE, engine="openpyxl")

def save_orders(df):
    try:
        df.to_excel(ORDERS_FILE, index=False, engine="openpyxl")
    except PermissionError:
        raise PermissionError("Cannot save orders.xlsx. Close the file if it's open.")

# -------------------- Routes -------------------- #
@products_bp.route("/")
def products_home():
    return redirect(url_for("products.details"))

@products_bp.route("/details")
def details():
    df = load_data()
    user_role = session["user"]["role"] if "user" in session else None
    user_id = session["user"]["id"] if "user" in session else None

    # Filter products for Seller
    if user_role == "Seller":
        df = df[df["SellerID"] == user_id]

    return render_template(
        "products/product_details.html",
        products=df.to_dict(orient="records"),
        role=user_role
    )

# -------------------- Add Product -------------------- #
@products_bp.route("/add", methods=["GET", "POST"])
def add():
    if "user" not in session:
        flash("Please login first.", "warning")
        return redirect(url_for("users.login"))

    current_user = session["user"]
    if current_user["role"] not in ["Seller", "Admin"]:
        flash("You cannot add products.", "danger")
        return redirect(url_for("products.details"))

    if request.method == "POST":
        name = request.form["name"]
        price = float(request.form["price"])
        stock = int(request.form["stock"])
        seller_id = current_user["id"] if current_user["role"] == "Seller" else 0  # Admin can be seller_id 0

        df = load_data()
        new_product_id = 1 if df.empty else df["ProductID"].max() + 1
        new_product = {
            "ProductID": new_product_id,
            "Name": name,
            "Price": price,
            "Stock": stock,
            "SellerID": seller_id
        }
        df = pd.concat([df, pd.DataFrame([new_product])], ignore_index=True)
        save_data(df)

        flash(f"Product '{name}' added successfully!", "success")
        return redirect(url_for("products.details"))

    return render_template("products/add.html")

# -------------------- Buy Route -------------------- #
@products_bp.route("/buy/<int:product_id>", methods=["GET", "POST"])
def buy(product_id):
    if "user" not in session:
        flash("Please login first to buy products.", "warning")
        return redirect(url_for("users.login"))

    df_products = load_data()
    product_list = df_products.loc[df_products["ProductID"] == product_id].to_dict(orient="records")
    if not product_list:
        flash("Product not found!", "danger")
        return redirect(url_for("products.details"))

    product = product_list[0]
    if product["Stock"] <= 0:
        flash("Product out of stock!", "warning")
        return redirect(url_for("products.details"))

    current_user = session["user"]
    if current_user["role"] not in ["Customer", "Seller"]:
        flash("Only customers or sellers can place orders.", "danger")
        return redirect(url_for("products.details"))

    if request.method == "POST":
        quantity = int(request.form.get("quantity", 1))
        if quantity > product["Stock"]:
            flash(f"Cannot buy {quantity} units. Only {product['Stock']} in stock.", "warning")
            return redirect(url_for("products.buy", product_id=product_id))

        # Save order in new Excel format
        df_orders = load_orders()
        new_order_id = 1 if df_orders.empty else df_orders["OrderID"].max() + 1
        new_order = {
            "OrderID": new_order_id,
            "UserID": current_user["id"],
            "ProductID": product["ProductID"],
            "Quantity": quantity,
            "OrderDate": datetime.now().strftime("%Y-%m-%d")
        }
        df_orders = pd.concat([df_orders, pd.DataFrame([new_order])], ignore_index=True)
        save_orders(df_orders)

        df_products.loc[df_products["ProductID"] == product_id, "Stock"] -= quantity
        save_data(df_products)

        flash(f"Successfully bought {quantity} unit(s) of '{product['Name']}'.", "success")
        return redirect(url_for("products.details"))

    return render_template("products/buy.html", product=product)

# -------------------- Edit Product -------------------- #
@products_bp.route("/edit/<int:product_id>", methods=["GET", "POST"])
def edit(product_id):
    if "user" not in session:
        flash("Please login first.", "warning")
        return redirect(url_for("users.login"))

    current_user = session["user"]
    df = load_data()
    product_list = df.loc[df["ProductID"] == product_id].to_dict(orient="records")
    if not product_list:
        flash("Product not found!", "danger")
        return redirect(url_for("products.details"))

    product = product_list[0]

    # Only Admin or the Seller who owns the product can edit
    if current_user["role"] == "Seller" and product["SellerID"] != current_user["id"]:
        flash("You cannot edit this product.", "danger")
        return redirect(url_for("products.details"))

    if request.method == "POST":
        df.loc[df["ProductID"] == product_id, ["Name", "Price", "Stock"]] = [
            request.form["name"],
            float(request.form["price"]),
            int(request.form["stock"])
        ]
        save_data(df)
        flash("Product updated successfully!", "success")
        return redirect(url_for("products.details"))

    return render_template("products/edit.html", product=product)

# -------------------- Delete Product -------------------- #
@products_bp.route("/delete/<int:product_id>")
def delete(product_id):
    if "user" not in session:
        flash("Please login first.", "warning")
        return redirect(url_for("users.login"))

    current_user = session["user"]
    df = load_data()
    product_list = df.loc[df["ProductID"] == product_id].to_dict(orient="records")
    if not product_list:
        flash("Product not found!", "danger")
        return redirect(url_for("products.details"))

    product = product_list[0]

    # Only Admin or Seller who owns the product can delete
    if current_user["role"] == "Seller" and product["SellerID"] != current_user["id"]:
        flash("You cannot delete this product.", "danger")
        return redirect(url_for("products.details"))

    df = df[df["ProductID"] != product_id]
    save_data(df)
    flash("Product deleted successfully!", "success")
    return redirect(url_for("products.details"))
