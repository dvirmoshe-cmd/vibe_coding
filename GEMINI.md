# SmartCafe HUJI - Project Context

## Problem
Students at HUJI waste 15-20 minutes in cafeteria lines during short breaks, losing study time and causing frustration.

## User
HUJI Students and Staff who need quick food/coffee during campus breaks.

## Product Function
A mobile-first persistent queue management and loyalty system for university cafeterias.

## Tech Stack
- Python 3.11
- FastAPI
- SQLite with Peewee ORM
- Tailwind CSS / Vanilla JS

## Never Change (Rules)
- DO NOT change the loyalty calculation logic (10 points = 1 free coffee).
- DO NOT change the stock_count decrement logic in the Order flow.
- ALWAYS use session-based authentication stored in the DB.

## Pipeline
1. Menu Interaction (IN: MenuItem ID) -> (OUT: Pending Order in DB).
2. Queue Logic (IN: Pending Order) -> (OUT: Live Queue Number to User).
3. Admin Action (IN: Order ID) -> (OUT: Status 'Ready' + Notification).

## Testing Rule
After every development segment, write tests for:
- Successful path (Valid data).
- Empty or Null inputs.
- Edge cases (e.g., ordering items with 0 stock).

