"""Seed a sample e-commerce SQLite database."""

import random
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

SCHEMA = """
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS categories;
CREATE TABLE categories (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    price REAL NOT NULL
);
CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    country TEXT NOT NULL,
    city TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    status TEXT NOT NULL CHECK (status IN ('pending','paid','shipped','delivered','cancelled')),
    created_at TEXT NOT NULL,
    total REAL NOT NULL
);
CREATE TABLE order_items (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL
);
"""

CATEGORIES = ["Electronics", "Home & Kitchen", "Clothing", "Books", "Sports", "Beauty"]
PRODUCT_NOUNS = {
    "Electronics": ["Headphones", "Speaker", "Webcam", "Charger", "Keyboard", "Monitor",
                    "Mouse", "Smartwatch", "Power Bank", "Tablet"],
    "Home & Kitchen": ["Blender", "Kettle", "Cutting Board", "Lamp", "Coffee Maker",
                       "Pan Set", "Vacuum", "Toaster", "Storage Box", "Cushion"],
    "Clothing": ["T-Shirt", "Jeans", "Hoodie", "Jacket", "Sneakers", "Socks Pack",
                 "Dress", "Scarf", "Cap", "Shorts"],
    "Books": ["Novel", "Cookbook", "Biography", "Atlas", "Workbook", "Comic",
              "Guidebook", "Poetry Collection", "Textbook", "Journal"],
    "Sports": ["Yoga Mat", "Dumbbells", "Water Bottle", "Running Belt", "Tent",
               "Football", "Jump Rope", "Bike Light", "Gym Bag", "Helmet"],
    "Beauty": ["Moisturizer", "Shampoo", "Perfume", "Lipstick", "Face Mask",
               "Sunscreen", "Hair Dryer", "Nail Kit", "Serum", "Body Lotion"],
}
ADJECTIVES = ["Classic", "Pro", "Eco", "Ultra", "Compact", "Deluxe"]
FIRST_NAMES = ["Alex", "Maria", "Chen", "Aisha", "Liam", "Sofia", "Kenji", "Olga",
               "Noah", "Priya", "Lucas", "Fatima", "Ethan", "Mei", "Diego", "Hana"]
LAST_NAMES = ["Smith", "Garcia", "Wang", "Khan", "Müller", "Rossi", "Sato", "Ivanova",
              "Brown", "Patel", "Silva", "Nguyen", "Kim", "Dubois", "Lopez", "Cohen"]
LOCATIONS = [
    ("United States", ["New York", "Austin", "Seattle"]),
    ("United Kingdom", ["London", "Manchester"]),
    ("Germany", ["Berlin", "Munich"]),
    ("France", ["Paris", "Lyon"]),
    ("Japan", ["Tokyo", "Osaka"]),
    ("Brazil", ["Sao Paulo", "Rio de Janeiro"]),
    ("Vietnam", ["Hanoi", "Ho Chi Minh City"]),
]
STATUSES = ["pending", "paid", "shipped", "delivered", "cancelled"]
STATUS_WEIGHTS = [5, 15, 15, 55, 10]

N_CUSTOMERS = 400
HISTORY_DAYS = 180


def seed(db_path: Path, today: date, rng_seed: int = 42) -> None:
    """Drop and recreate the sample shop database at ``db_path``."""
    rng = random.Random(rng_seed)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(SCHEMA)

        conn.executemany(
            "INSERT INTO categories VALUES (?, ?)", list(enumerate(CATEGORIES, 1))
        )

        products = []
        for cat_id, cat in enumerate(CATEGORIES, 1):
            for noun in PRODUCT_NOUNS[cat]:
                name = f"{rng.choice(ADJECTIVES)} {noun}"
                products.append((len(products) + 1, name, cat_id,
                                 round(rng.uniform(5, 400), 2)))
        conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", products)

        start = today - timedelta(days=HISTORY_DAYS)
        customers = []
        for cid in range(1, N_CUSTOMERS + 1):
            first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
            country, cities = rng.choice(LOCATIONS)
            joined = start - timedelta(days=rng.randint(0, 365))
            customers.append((cid, f"{first} {last}", f"{first}.{last}{cid}@example.com".lower(),
                              country, rng.choice(cities), joined.isoformat()))
        conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)", customers)

        order_id = item_id = 0
        orders, items = [], []
        for offset in range(HISTORY_DAYS + 1):
            day = start + timedelta(days=offset)
            for _ in range(rng.randint(15, 60)):
                order_id += 1
                created = datetime(day.year, day.month, day.day) + timedelta(
                    seconds=rng.randint(0, 86399)
                )
                total = 0.0
                for product in rng.sample(products, rng.randint(1, 4)):
                    item_id += 1
                    qty = rng.randint(1, 3)
                    total += qty * product[3]
                    items.append((item_id, order_id, product[0], qty, product[3]))
                orders.append((
                    order_id, rng.randint(1, N_CUSTOMERS),
                    rng.choices(STATUSES, STATUS_WEIGHTS)[0],
                    created.isoformat(sep=" "), round(total, 2),
                ))
        conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", orders)
        conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", items)
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    from backend.settings import get_settings

    target = get_settings(require_key=False).shop_db
    seed(target, date.today())
    print(f"Seeded {target}")
