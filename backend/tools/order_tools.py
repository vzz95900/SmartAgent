"""
Order database tools — Functions for order lookup and management.
"""

from sqlalchemy.orm import Session
from backend.models import Order


def get_order(db: Session, order_number: str) -> Order | None:
    """Look up an order by order number."""
    return db.query(Order).filter(Order.order_number == order_number).first()


def get_orders_by_customer(db: Session, customer_id: str) -> list[Order]:
    """Get all orders for a customer, sorted by date (newest first)."""
    return (
        db.query(Order)
        .filter(Order.customer_id == customer_id)
        .order_by(Order.ordered_at.desc())
        .all()
    )


def get_most_recent_order(db: Session, customer_id: str) -> Order | None:
    """Get the most recent order for a customer."""
    return (
        db.query(Order)
        .filter(Order.customer_id == customer_id)
        .order_by(Order.ordered_at.desc())
        .first()
    )


def update_order_status(db: Session, order_id: str, status: str) -> Order | None:
    """Update an order's status."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if order:
        order.status = status
        db.commit()
        db.refresh(order)
    return order
