"""
Seed data for the Smart Customer Support Agent.
Populates the database with sample customers, products, and orders.
Idempotent — skips seeding if data already exists.
"""

import json
import random
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy.orm import Session
from backend.database import SessionLocal
from backend.models import Customer, Product, Order
from backend.config import settings


def seed_customers(db: Session) -> list[Customer]:
    """Seed 5 sample customers."""
    customers_data = [
        {"name": "Aarav Sharma", "email": "aarav@email.com", "phone": "+91-9876543210"},
        {"name": "Priya Patel", "email": "priya@email.com", "phone": "+91-9876543211"},
        {"name": "Rohit Kumar", "email": "rohit@email.com", "phone": "+91-9876543212"},
        {"name": "Sneha Reddy", "email": "sneha@email.com", "phone": "+91-9876543213"},
        {"name": "Vikram Singh", "email": "vikram@email.com", "phone": "+91-9876543214"},
    ]

    customers = []
    for data in customers_data:
        customer = Customer(
            id=str(uuid4()),
            name=data["name"],
            email=data["email"],
            phone=data["phone"],
            created_at=datetime.utcnow() - timedelta(days=random.randint(30, 180)),
        )
        db.add(customer)
        customers.append(customer)

    db.flush()
    return customers


def seed_products(db: Session) -> list[Product]:
    """Seed 18 products across categories with INR/USD pricing."""
    # Base prices in INR — will be converted if currency is USD
    is_usd = settings.CURRENCY == "USD"
    conversion = 0.012 if is_usd else 1  # Approximate INR to USD

    products_data = [
        # Electronics
        {
            "name": "Sony WH-1000XM5 Wireless Headphones",
            "category": "electronics",
            "price": round(24990 * conversion, 2),
            "description": "Industry-leading noise cancellation with Auto NC Optimizer. Crystal clear hands-free calling with 4 beamforming microphones. Up to 30 hours battery life.",
            "specs": json.dumps({"brand": "Sony", "type": "Over-Ear", "connectivity": "Bluetooth 5.2", "battery": "30 hours", "noise_cancellation": "Yes", "weight": "250g"}),
            "in_stock": True,
        },
        {
            "name": "Apple Watch SE (2nd Gen)",
            "category": "electronics",
            "price": round(29900 * conversion, 2),
            "description": "Smart health monitoring with crash detection, fall detection, and heart rate alerts. Swimproof design with GPS tracking.",
            "specs": json.dumps({"brand": "Apple", "display": "44mm OLED", "water_resistance": "50m", "battery": "18 hours", "sensors": "Heart rate, accelerometer, gyroscope"}),
            "in_stock": True,
        },
        {
            "name": "boAt Airdopes 141 Wireless Earbuds",
            "category": "electronics",
            "price": round(1299 * conversion, 2),
            "description": "True wireless earbuds with 42 hours of playback. IPX4 water resistance. ENx noise cancelling for calls.",
            "specs": json.dumps({"brand": "boAt", "type": "In-Ear TWS", "battery": "42 hours (with case)", "water_resistance": "IPX4", "driver": "8mm"}),
            "in_stock": True,
        },
        {
            "name": "Ambrane 20000mAh Power Bank",
            "category": "electronics",
            "price": round(1499 * conversion, 2),
            "description": "20000mAh lithium polymer power bank with 20W fast charging. Triple output ports. Charge 3 devices simultaneously.",
            "specs": json.dumps({"brand": "Ambrane", "capacity": "20000mAh", "fast_charging": "20W", "ports": "2 USB-A + 1 USB-C", "weight": "420g"}),
            "in_stock": True,
        },
        {
            "name": "Samsung Galaxy Tab A9",
            "category": "electronics",
            "price": round(12999 * conversion, 2),
            "description": "8.7-inch display tablet perfect for entertainment and productivity. Expandable storage up to 1TB. Long-lasting 5100mAh battery.",
            "specs": json.dumps({"brand": "Samsung", "display": "8.7 inch TFT", "storage": "64GB", "ram": "4GB", "battery": "5100mAh", "os": "Android 13"}),
            "in_stock": False,
        },
        # Clothing
        {
            "name": "Urban Classic Cotton T-Shirt",
            "category": "clothing",
            "price": round(799 * conversion, 2),
            "description": "Premium 100% combed cotton t-shirt. Pre-shrunk fabric with reinforced shoulder seams. Available in 8 colors.",
            "specs": json.dumps({"material": "100% Cotton", "fit": "Regular", "sizes": "S, M, L, XL, XXL", "care": "Machine wash cold"}),
            "in_stock": True,
        },
        {
            "name": "Woodland Explorer Jacket",
            "category": "clothing",
            "price": round(4599 * conversion, 2),
            "description": "Water-resistant outdoor jacket with detachable hood. Multiple utility pockets. Windproof and breathable.",
            "specs": json.dumps({"brand": "Woodland", "material": "Nylon/Polyester blend", "water_resistance": "Yes", "pockets": "6", "sizes": "M, L, XL, XXL"}),
            "in_stock": True,
        },
        {
            "name": "Levi's 511 Slim Fit Jeans",
            "category": "clothing",
            "price": round(3299 * conversion, 2),
            "description": "Classic slim fit jeans with stretch comfort. Sits below waist with a slim leg. Versatile medium indigo wash.",
            "specs": json.dumps({"brand": "Levi's", "fit": "Slim", "material": "98% Cotton, 2% Elastane", "wash": "Medium Indigo", "sizes": "28-38"}),
            "in_stock": True,
        },
        {
            "name": "Nike Sportswear Club Fleece Hoodie",
            "category": "clothing",
            "price": round(3495 * conversion, 2),
            "description": "Soft brushed-back fleece hoodie with kangaroo pocket. Ribbed cuffs and hem. Relaxed fit for all-day comfort.",
            "specs": json.dumps({"brand": "Nike", "material": "80% Cotton, 20% Polyester", "fit": "Relaxed", "features": "Kangaroo pocket, drawstring hood"}),
            "in_stock": True,
        },
        # Footwear
        {
            "name": "Adidas Ultraboost Light Running Shoes",
            "category": "footwear",
            "price": round(16999 * conversion, 2),
            "description": "Ultra-light running shoes with BOOST midsole for maximum energy return. Continental rubber outsole for superior grip. Primeknit+ upper.",
            "specs": json.dumps({"brand": "Adidas", "type": "Running", "sole": "BOOST midsole", "upper": "Primeknit+", "weight": "280g", "sizes": "6-12 UK"}),
            "in_stock": True,
        },
        {
            "name": "Puma RS-X Reinvention Sneakers",
            "category": "footwear",
            "price": round(8999 * conversion, 2),
            "description": "Bold retro-inspired sneakers with running system cushioning. Chunky design with mixed material upper.",
            "specs": json.dumps({"brand": "Puma", "type": "Lifestyle", "sole": "RS cushioning", "material": "Mesh/Leather/Suede", "sizes": "6-11 UK"}),
            "in_stock": True,
        },
        # Home & Accessories
        {
            "name": "Wildcraft Expedition Backpack 45L",
            "category": "home",
            "price": round(3499 * conversion, 2),
            "description": "45-liter adventure backpack with rain cover. Padded shoulder straps and hip belt. Multiple compartments with laptop sleeve.",
            "specs": json.dumps({"brand": "Wildcraft", "capacity": "45L", "material": "Polyester 600D", "laptop_sleeve": "Up to 15.6 inch", "rain_cover": "Included"}),
            "in_stock": True,
        },
        {
            "name": "Milton Thermosteel Water Bottle 1L",
            "category": "home",
            "price": round(899 * conversion, 2),
            "description": "Vacuum insulated stainless steel bottle. Keeps drinks hot for 24 hours and cold for 24 hours. Leak-proof lid.",
            "specs": json.dumps({"brand": "Milton", "capacity": "1 Litre", "material": "Stainless Steel 304", "insulation": "24hr hot/cold", "weight": "350g"}),
            "in_stock": True,
        },
        {
            "name": "Philips LED Desk Lamp",
            "category": "home",
            "price": round(2499 * conversion, 2),
            "description": "Adjustable LED desk lamp with 4 brightness levels and 3 color temperatures. Eye-comfort technology reduces flicker and glare.",
            "specs": json.dumps({"brand": "Philips", "brightness": "4 levels", "color_temp": "3000K-6500K", "power": "10W", "features": "USB charging port, touch control"}),
            "in_stock": True,
        },
        {
            "name": "SPACES Cushion Set (Pack of 5)",
            "category": "home",
            "price": round(1999 * conversion, 2),
            "description": "Set of 5 premium cushion covers with fillers. Soft velvet finish in earthy tones. Machine washable covers.",
            "specs": json.dumps({"brand": "SPACES", "quantity": "5 pieces", "size": "16x16 inches", "material": "Velvet cover, polyester filler", "care": "Machine washable covers"}),
            "in_stock": True,
        },
        {
            "name": "Noise ColorFit Pro 5 Smartwatch",
            "category": "electronics",
            "price": round(4999 * conversion, 2),
            "description": "1.85-inch AMOLED display smartwatch with Bluetooth calling. 100+ sports modes. SpO2 and heart rate monitoring.",
            "specs": json.dumps({"brand": "Noise", "display": "1.85 inch AMOLED", "battery": "7 days", "features": "BT calling, SpO2, HR", "water_resistance": "IP68"}),
            "in_stock": True,
        },
        {
            "name": "Campus Oxyfit Running Shoes",
            "category": "footwear",
            "price": round(1899 * conversion, 2),
            "description": "Lightweight mesh running shoes with memory foam insole. EVA sole for cushioning. Perfect for daily runs and gym workouts.",
            "specs": json.dumps({"brand": "Campus", "type": "Running", "sole": "EVA", "upper": "Mesh", "insole": "Memory foam", "sizes": "6-12 UK"}),
            "in_stock": False,
        },
        {
            "name": "Ray-Ban Aviator Classic Sunglasses",
            "category": "accessories",
            "price": round(7990 * conversion, 2),
            "description": "Iconic aviator sunglasses with polarized G-15 lenses. Gold metal frame with comfortable temple tips.",
            "specs": json.dumps({"brand": "Ray-Ban", "lens": "Polarized G-15", "frame": "Gold metal", "uv_protection": "100% UV", "size": "58mm"}),
            "in_stock": True,
        },
    ]

    products = []
    for data in products_data:
        product = Product(id=str(uuid4()), **data)
        db.add(product)
        products.append(product)

    db.flush()
    return products


def seed_orders(db: Session, customers: list[Customer], products: list[Product]) -> list[Order]:
    """Seed 18 orders with varied statuses and dates."""
    now = datetime.utcnow()

    # Status configurations with tracking info
    order_configs = [
        # Customer 0 (Aarav) - 4 orders
        {"customer_idx": 0, "product_idx": 0, "status": "delivered", "days_ago": 5, "tracking": "TRK-IN-78432"},
        {"customer_idx": 0, "product_idx": 5, "status": "shipped", "days_ago": 2, "tracking": "TRK-IN-78433"},
        {"customer_idx": 0, "product_idx": 11, "status": "placed", "days_ago": 0, "tracking": None},
        {"customer_idx": 0, "product_idx": 2, "status": "delivered", "days_ago": 45, "tracking": "TRK-IN-78420"},
        # Customer 1 (Priya) - 4 orders
        {"customer_idx": 1, "product_idx": 1, "status": "out_for_delivery", "days_ago": 3, "tracking": "TRK-IN-78434"},
        {"customer_idx": 1, "product_idx": 8, "status": "delivered", "days_ago": 10, "tracking": "TRK-IN-78425"},
        {"customer_idx": 1, "product_idx": 14, "status": "delivered", "days_ago": 35, "tracking": "TRK-IN-78415"},
        {"customer_idx": 1, "product_idx": 9, "status": "shipped", "days_ago": 1, "tracking": "TRK-IN-78435"},
        # Customer 2 (Rohit) - 4 orders
        {"customer_idx": 2, "product_idx": 3, "status": "delivered", "days_ago": 12, "tracking": "TRK-IN-78426"},
        {"customer_idx": 2, "product_idx": 7, "status": "shipped", "days_ago": 5, "tracking": "TRK-IN-78436"},  # Delayed!
        {"customer_idx": 2, "product_idx": 10, "status": "confirmed", "days_ago": 1, "tracking": None},
        {"customer_idx": 2, "product_idx": 15, "status": "cancelled", "days_ago": 20, "tracking": None},
        # Customer 3 (Sneha) - 3 orders
        {"customer_idx": 3, "product_idx": 6, "status": "delivered", "days_ago": 8, "tracking": "TRK-IN-78428"},
        {"customer_idx": 3, "product_idx": 13, "status": "out_for_delivery", "days_ago": 4, "tracking": "TRK-IN-78437"},
        {"customer_idx": 3, "product_idx": 17, "status": "delivered", "days_ago": 50, "tracking": "TRK-IN-78410"},
        # Customer 4 (Vikram) - 3 orders
        {"customer_idx": 4, "product_idx": 4, "status": "shipped", "days_ago": 3, "tracking": "TRK-IN-78438"},
        {"customer_idx": 4, "product_idx": 12, "status": "delivered", "days_ago": 14, "tracking": "TRK-IN-78427"},
        {"customer_idx": 4, "product_idx": 16, "status": "placed", "days_ago": 0, "tracking": None},
    ]

    orders = []
    for i, config in enumerate(order_configs):
        customer = customers[config["customer_idx"]]
        product = products[config["product_idx"]]
        ordered_at = now - timedelta(days=config["days_ago"])

        # Estimated delivery is 5 days after order
        estimated_delivery = ordered_at + timedelta(days=5)

        # Delivered date
        delivered_at = None
        if config["status"] == "delivered":
            delivered_at = ordered_at + timedelta(days=random.randint(3, 6))

        # For the delayed order (Rohit's jeans, shipped 5 days ago but est delivery was 3 days ago)
        if config["customer_idx"] == 2 and config["product_idx"] == 7:
            estimated_delivery = now - timedelta(days=2)  # Overdue by 2 days

        order = Order(
            id=str(uuid4()),
            order_number=f"ORD-{1001 + i}",
            customer_id=customer.id,
            product_id=product.id,
            product_name=product.name,
            quantity=random.choice([1, 1, 1, 2]),  # Mostly single items
            amount=product.price * random.choice([1, 1, 1, 2]),
            status=config["status"],
            tracking_number=config["tracking"],
            ordered_at=ordered_at,
            estimated_delivery=estimated_delivery,
            delivered_at=delivered_at,
        )
        db.add(order)
        orders.append(order)

    db.flush()
    return orders


def seed_database():
    """Main seeding function. Idempotent — skips if data exists."""
    db = SessionLocal()
    try:
        # Check if data already exists
        existing_customers = db.query(Customer).count()
        if existing_customers > 0:
            print(f"  ✓ Database already seeded ({existing_customers} customers, skipping)")
            return

        # Seed in order
        customers = seed_customers(db)
        products = seed_products(db)
        orders = seed_orders(db, customers, products)

        db.commit()
        print(f"  ✓ Seeded: {len(customers)} customers, {len(products)} products, {len(orders)} orders")

    except Exception as e:
        db.rollback()
        print(f"  ❌ Seeding failed: {e}")
        raise
    finally:
        db.close()
