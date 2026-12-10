"""
store.py - the tiny JSON 'database' for the demo (see README: Term 2 swaps this for Django).
Two files in the data/ folder:
  orders.json  - every order reference we have seen and its status (BR-12, status tasks)
  stock.json   - units available per producer (deduct-stock)
"""
import json
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SEED_STOCK = {"farm-a": 50, "bakery-b": 50}


def load(name, default):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(name, data):
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)  # write whole file first, then swap: never a half-written file


def reset_stock():
    """Run every time the worker starts, so repeated tests never run the shelves empty."""
    save("stock.json", dict(SEED_STOCK))
