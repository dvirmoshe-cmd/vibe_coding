from peewee import *
import datetime
import os
import secrets

# Database initialization
db_path = 'cafeteria.db'
db = SqliteDatabase(db_path)

class BaseModel(Model):
    class Meta:
        database = db

class User(BaseModel):
    username = CharField(unique=True)
    password_hash = CharField()
    loyalty_points = IntegerField(default=0)
    is_admin = BooleanField(default=False)

class Session(BaseModel):
    session_token = CharField(unique=True)
    user = ForeignKeyField(User, backref='sessions')
    expires_at = DateTimeField()

class MenuItem(BaseModel):
    name = CharField()
    price = FloatField()
    ingredients = TextField()
    image_path = CharField(null=True)
    is_available = BooleanField(default=True)
    stock_count = IntegerField(default=50)
    category = CharField(default='General') # Coffee, Pastry, General

class Order(BaseModel):
    user = ForeignKeyField(User, backref='orders', null=True) # Null for guest/legacy
    customer_name = CharField()
    items_list = TextField()  # Stores as JSON string
    status = CharField(default='pending')  # pending, ready, completed
    final_price = FloatField(default=0.0)
    timestamp = DateTimeField(default=datetime.datetime.now)

def init_db():
    db.connect()
    # Dropping tables and re-creating for V2 schema upgrade simplicity
    db.drop_tables([User, Session, MenuItem, Order])
    db.create_tables([User, Session, MenuItem, Order])
    print("Database tables re-initialized for V2 successfully.")

if __name__ == '__main__':
    init_db()
