from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request, Response, Depends
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from database import db, MenuItem, Order, User, Session
import os
import shutil
import json
import uuid
import datetime
import hashlib
import secrets
from typing import List, Optional

app = FastAPI()

# Configuration
UPLOAD_DIR = "uploads"
STATIC_DIR = "static"
ADMIN_COOKIE = "admin_session"
CUSTOMER_COOKIE = "customer_session"

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# --- Auth Utilities ---

def hash_password(password: str):
    salt = secrets.token_hex(8)
    h = hashlib.sha256((password + salt).encode()).hexdigest()
    return f"{salt}:{h}"

def verify_password(password: str, hashed_password: str):
    salt, h = hashed_password.split(":")
    return hashlib.sha256((password + salt).encode()).hexdigest() == h

async def get_current_user(request: Request):
    # Check both cookies for session isolation
    token = request.cookies.get(ADMIN_COOKIE) or request.cookies.get(CUSTOMER_COOKIE)
    if not token:
        return None
    try:
        session = Session.get(Session.session_token == token, Session.expires_at > datetime.datetime.now())
        return session.user
    except Session.DoesNotExist:
        return None

# --- Middlewares ---

@app.middleware("http")
async def db_session_middleware(request: Request, call_next):
    db.connect(reuse_if_open=True)
    request.state.user = await get_current_user(request)
    try:
        response = await call_next(request)
    finally:
        if not db.is_closed():
            db.close()
    return response

# --- Helper Functions ---

def get_wait_time():
    pending_count = Order.select().where(Order.status == 'pending').count()
    return pending_count * 5

# --- Routes ---

@app.get("/", response_class=HTMLResponse)
async def customer_home(request: Request):
    if not request.state.user:
        return RedirectResponse(url="/login")
    return FileResponse("static/index.html")

@app.get("/login", response_class=HTMLResponse)
async def login_page():
    return FileResponse("static/login.html")

@app.get("/admin", response_class=HTMLResponse)
async def admin_home(request: Request):
    user = request.state.user
    if not user or not user.is_admin:
        return RedirectResponse(url="/admin/login")
    return FileResponse("static/admin_dashboard.html")

@app.get("/admin/login", response_class=HTMLResponse)
async def admin_login_page():
    return FileResponse("static/admin_login.html")

# --- API: Auth ---

@app.post("/api/auth/signup")
async def signup(username: str = Form(...), password: str = Form(...)):
    if User.select().where(User.username == username).exists():
        raise HTTPException(status_code=400, detail="Username already exists")
    
    # First user is admin for convenience in this dev environment
    is_admin = not User.select().exists()
    
    user = User.create(
        username=username,
        password_hash=hash_password(password),
        is_admin=is_admin
    )
    return {"status": "success", "username": user.username}

@app.post("/api/auth/login")
async def login(response: Response, username: str = Form(...), password: str = Form(...)):
    try:
        user = User.get(User.username == username)
        if not verify_password(password, user.password_hash):
            raise HTTPException(status_code=400, detail="Invalid password")
        
        token = secrets.token_urlsafe(32)
        Session.create(
            session_token=token,
            user=user,
            expires_at=datetime.datetime.now() + datetime.timedelta(days=7)
        )
        
        # Determine cookie name based on user role for isolation
        cookie_name = ADMIN_COOKIE if user.is_admin else CUSTOMER_COOKIE
        response.set_cookie(key=cookie_name, value=token, httponly=True)
        return {"status": "success", "is_admin": user.is_admin}
    except User.DoesNotExist:
        raise HTTPException(status_code=400, detail="User not found")

@app.post("/api/auth/logout")
async def logout(response: Response, request: Request):
    # Try to clear both potential cookies
    for cookie_name in [ADMIN_COOKIE, CUSTOMER_COOKIE]:
        token = request.cookies.get(cookie_name)
        if token:
            Session.delete().where(Session.session_token == token).execute()
        response.delete_cookie(cookie_name)
    return {"status": "success"}

@app.get("/api/auth/me")
async def get_me(request: Request):
    user = request.state.user
    if not user:
        raise HTTPException(status_code=401)
    return {
        "username": user.username,
        "is_admin": user.is_admin,
        "loyalty_points": user.loyalty_points
    }

# --- API: Menu Management ---

@app.get("/api/menu")
async def get_menu():
    items = MenuItem.select().where(MenuItem.stock_count > 0, MenuItem.is_available == True).dicts()
    return list(items)

@app.post("/api/admin/menu")
async def add_menu_item(
    request: Request,
    name: str = Form(...),
    price: float = Form(...),
    ingredients: str = Form(...),
    category: str = Form(...), # Coffee, Pastry, Sandwiches, General
    stock: int = Form(...),
    image: UploadFile = File(...)
):
    if not request.state.user or not request.state.user.is_admin:
        raise HTTPException(status_code=403)
        
    file_ext = os.path.splitext(image.filename)[1]
    filename = f"{uuid.uuid4()}{file_ext}"
    file_path = os.path.join(UPLOAD_DIR, filename)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(image.file, buffer)
    
    item = MenuItem.create(
        name=name,
        price=price,
        ingredients=ingredients,
        category=category,
        stock_count=stock,
        image_path=f"/uploads/{filename}"
    )
    return {"status": "success", "id": item.id}

@app.post("/api/admin/daily-reset")
async def daily_reset(request: Request):
    if not request.state.user or not request.state.user.is_admin:
        raise HTTPException(status_code=403)
    MenuItem.update(stock_count=50, is_available=True).execute()
    return {"status": "success"}

@app.post("/admin/product/edit/{product_id}")
async def update_product(
    product_id: int,
    new_stock: int = Form(...),
    new_image_url: str = Form(...),
    form_product_id: int = Form(..., alias="product_id"),
    request: Request = None
):
    if not request.state.user or not request.state.user.is_admin:
        raise HTTPException(status_code=403)
    
    if new_stock < 0:
        raise HTTPException(status_code=400, detail="Stock cannot be negative")
    
    try:
        # We use product_id from the URL as it's the primary identifier for the resource
        item = MenuItem.get_by_id(product_id)
        item.stock_count = new_stock
        item.image_path = new_image_url
        item.save()
        return {"status": "success"}
    except MenuItem.DoesNotExist:
        raise HTTPException(status_code=404, detail="Product not found")

# --- API: Order Management ---

@app.post("/api/order")
async def create_order(
    request: Request,
    items: str = Form(...)  # JSON string
):
    user = request.state.user
    if not user: raise HTTPException(status_code=401)
    
    cart = json.loads(items)
    final_price = 0.0
    coffees_in_cart = 0
    pastries_in_cart = 0
    
    # First pass: stock check and basic classification
    for c_item in cart:
        db_item = MenuItem.get_by_id(c_item['id'])
        if db_item.stock_count < c_item['qty']:
            raise HTTPException(status_code=400, detail=f"Not enough stock for {db_item.name}")
        
        if db_item.category == 'Coffee': coffees_in_cart += c_item['qty']
        if db_item.category == 'Pastry': pastries_in_cart += c_item['qty']
        
        final_price += db_item.price * c_item['qty']

    # --- Business Logic: Promotions ---
    
    # 1. Combo Deal: Coffee + Pastry = 15 NIS
    num_combos = min(coffees_in_cart, pastries_in_cart)
    if num_combos > 0:
        coffee_item = MenuItem.select().where(MenuItem.category == 'Coffee').first()
        pastry_item = MenuItem.select().where(MenuItem.category == 'Pastry').first()
        if coffee_item and pastry_item:
            discount_per_combo = (coffee_item.price + pastry_item.price) - 15
            if discount_per_combo > 0:
                final_price -= (discount_per_combo * num_combos)

    # 2. Loyalty Program: 11th Coffee Free
    current_points = user.loyalty_points
    free_coffees = 0
    temp_points = current_points
    for _ in range(coffees_in_cart):
        temp_points += 1
        if temp_points > 10:
            free_coffees += 1
            temp_points = 0
            
    if free_coffees > 0:
        coffee_item = MenuItem.select().where(MenuItem.category == 'Coffee').first()
        if coffee_item:
            final_price -= (coffee_item.price * free_coffees)

    # Update User and Stock
    user.loyalty_points = temp_points
    user.save()
    
    for c_item in cart:
        db_item = MenuItem.get_by_id(c_item['id'])
        db_item.stock_count -= c_item['qty']
        if db_item.stock_count <= 0:
            db_item.is_available = False
        db_item.save()

    order = Order.create(
        user=user,
        customer_name=user.username,
        items_list=items,
        status='pending',
        final_price=max(0, final_price)
    )
    return {"status": "success", "order_id": order.id, "final_price": final_price}

@app.get("/api/order/{order_id}")
async def get_order_status(order_id: int, request: Request):
    try:
        order = Order.select().where(Order.id == order_id).dicts().get()
        return order
    except:
        raise HTTPException(status_code=404)

@app.get("/api/admin/orders")
async def get_all_orders(request: Request):
    if not request.state.user or not request.state.user.is_admin:
        raise HTTPException(status_code=403)
    # Return orders in chronological order (ASC) as per kitchen queue requirements
    orders = Order.select().where(Order.status << ['pending', 'ready']).order_by(Order.timestamp.asc()).dicts()
    return list(orders)

@app.get("/api/admin/customers")
async def get_customers(request: Request):
    if not request.state.user or not request.state.user.is_admin:
        raise HTTPException(status_code=403)
    users = User.select().dicts()
    results = []
    for u in users:
        total_orders = Order.select().where(Order.user == u['id']).count()
        results.append({**u, "total_orders": total_orders})
    return results

@app.put("/api/admin/order/{order_id}/status")
async def update_order_status(order_id: int, status: str = Form(...), request: Request = None):
    if not request.state.user or not request.state.user.is_admin:
        raise HTTPException(status_code=403)
    order = Order.get_by_id(order_id)
    order.status = status
    order.save()
    return {"status": "success"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
