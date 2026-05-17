# SmartCafe HUJI - Project Context

## Problem
Students at HUJI waste 15-20 minutes in cafeteria lines during short breaks, losing study time and causing frustration.

## User
- HUJI Students & Staff (Customers).
- Cafeteria Staff & Owners (Admins).

## Product Function
A dual-sided real-time web application separating Customer ordering and Admin fulfillment to eliminate physical queues.

## Access Pipelines
- **Admin Authentication**: (IN: Username + Password at `/admin/login`) -> (OUT: Set admin session cookie -> Redirect to `/admin`).
- **Customer Authentication**: (IN: Username + Password at `/login`) -> (OUT: Set customer session cookie -> Redirect to `/`).
- **Isolation Rule**: Admin and Customer sessions must remain completely isolated using distinct logic to prevent session overriding during local testing.

## Core Pipelines (Step-by-Step Flow)

### 1. Admin Menu Management
- **Flow**: (IN: Admin inputs Name, Price, Ingredients, Stock, and Image URL at `/admin`) -> (OUT: Peewee ORM writes/updates row in `cafeteria.db`).
- **Result**: Immediate state change in the master inventory table, making items available for customers.

### 2. Customer Menu & Ordering
- **Flow**: (IN: Customer requests `/` -> Server reads active `cafeteria.db` menu items where stock_count > 0 and is_available is True) -> (OUT: Renders dynamic grid with live prices, names, and images updated by Admin).
- **Action**: (IN: Customer selects items + clicks "Confirm Order") -> (OUT: Decrements `stock_count` in DB -> Creates Order record with status `pending`).

### 3. Kitchen Queue & Order Resolution
- **Flow**: (IN: New Order created in DB) -> (OUT: Live Kitchen Board at `/admin` fetches the pending order chronologically).
- **Action**: (IN: Admin prepares order + clicks "Authorize Pick-up") -> (OUT: Database status updates from `pending` to `ready`).

### 4. Customer Live Status Update
- **Flow**: (IN: Customer ticket view polls `/api/order/{id}` every 5 seconds) -> (OUT: Screen updates reactively from "Preparing in Kitchen..." to "Order Ready for Pickup!").

## Testing Rule
After every development segment, write tests for:
- Successful path (Valid data).
- Empty or Null inputs.
- Edge cases (e.g., ordering items with 0 stock or negative stock management).