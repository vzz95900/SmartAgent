"""
Refund database tools — Functions for refund eligibility and processing.
"""

from datetime import datetime
from sqlalchemy.orm import Session
from backend.models import Order, RefundRequest


def check_refund_eligibility(db: Session, order_id: str) -> dict:
    """Check if an order is eligible for refund."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        return {"eligible": False, "reason": "Order not found"}

    if order.status in ("returned", "cancelled"):
        return {"eligible": False, "reason": f"Order already {order.status}"}

    if order.status not in ("delivered",):
        return {"eligible": False, "reason": f"Order status is {order.status}, not yet delivered"}

    # Check for existing refund request
    existing = db.query(RefundRequest).filter(
        RefundRequest.order_id == order_id,
        RefundRequest.status.in_(["pending", "approved", "processed"]),
    ).first()
    if existing:
        return {"eligible": False, "reason": "Refund already requested"}

    return {"eligible": True, "reason": "Eligible for refund"}


def process_refund(
    db: Session,
    order_id: str,
    customer_id: str,
    reason: str,
    amount: float,
) -> RefundRequest:
    """Create a refund request and update order status."""
    refund = RefundRequest(
        order_id=order_id,
        customer_id=customer_id,
        reason=reason,
        amount=amount,
        status="approved",
    )
    db.add(refund)

    # Update order status
    order = db.query(Order).filter(Order.id == order_id).first()
    if order:
        order.status = "returned"

    db.commit()
    db.refresh(refund)
    return refund
