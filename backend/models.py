"""
SQLAlchemy ORM models for the Smart Customer Support Agent.
Defines: Customer, Product, Order, Conversation, Message, Ticket, RefundRequest
"""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    Column, String, Integer, Float, Boolean, Text, DateTime, ForeignKey
)
from sqlalchemy.orm import relationship
from backend.database import Base


class Customer(Base):
    __tablename__ = "customers"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    phone = Column(String(15))
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    orders = relationship("Order", back_populates="customer", lazy="dynamic")
    conversations = relationship("Conversation", back_populates="customer", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Product(Base):
    __tablename__ = "products"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    name = Column(String(200), nullable=False)
    category = Column(String(50))  # electronics, clothing, footwear, accessories, home
    price = Column(Float, nullable=False)
    description = Column(Text)
    specs = Column(Text)  # JSON string of specifications
    in_stock = Column(Boolean, default=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "price": self.price,
            "description": self.description,
            "specs": self.specs,
            "in_stock": self.in_stock,
        }


class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    order_number = Column(String(20), unique=True)  # e.g., "ORD-4521"
    customer_id = Column(String, ForeignKey("customers.id"))
    product_id = Column(String, ForeignKey("products.id"))
    product_name = Column(String(200))
    quantity = Column(Integer, default=1)
    amount = Column(Float)
    status = Column(String(30))  # placed, confirmed, shipped, out_for_delivery, delivered, returned, cancelled
    tracking_number = Column(String(50))
    ordered_at = Column(DateTime)
    estimated_delivery = Column(DateTime)
    delivered_at = Column(DateTime, nullable=True)

    # Relationships
    customer = relationship("Customer", back_populates="orders")
    product = relationship("Product")

    def to_dict(self):
        return {
            "id": self.id,
            "order_number": self.order_number,
            "customer_id": self.customer_id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "amount": self.amount,
            "status": self.status,
            "tracking_number": self.tracking_number,
            "ordered_at": self.ordered_at.isoformat() if self.ordered_at else None,
            "estimated_delivery": self.estimated_delivery.isoformat() if self.estimated_delivery else None,
            "delivered_at": self.delivered_at.isoformat() if self.delivered_at else None,
        }


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    customer_id = Column(String, ForeignKey("customers.id"))
    channel = Column(String(20), default="web_chat")
    status = Column(String(20), default="active")  # active, resolved, escalated
    resolved_by = Column(String(20), nullable=True)  # agent, human
    satisfaction_score = Column(Integer, nullable=True)  # 1-5
    started_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)

    # Relationships
    customer = relationship("Customer", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", order_by="Message.created_at")
    tickets = relationship("Ticket", back_populates="conversation")

    def to_dict(self):
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "channel": self.channel,
            "status": self.status,
            "resolved_by": self.resolved_by,
            "satisfaction_score": self.satisfaction_score,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "message_count": len(self.messages) if self.messages else 0,
        }


class Message(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    conversation_id = Column(String, ForeignKey("conversations.id"))
    role = Column(String(10))  # customer, agent, system
    content = Column(Text)
    intent = Column(String(50), nullable=True)
    sentiment_score = Column(Float, nullable=True)  # -1.0 to 1.0
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    conversation = relationship("Conversation", back_populates="messages")

    def to_dict(self):
        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "role": self.role,
            "content": self.content,
            "intent": self.intent,
            "sentiment_score": self.sentiment_score,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    conversation_id = Column(String, ForeignKey("conversations.id"))
    priority = Column(String(10))  # low, medium, high, critical
    category = Column(String(50))
    summary = Column(Text)  # AI-generated summary
    assigned_to = Column(String(100), nullable=True)
    status = Column(String(20), default="open")  # open, in_progress, resolved
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    conversation = relationship("Conversation", back_populates="tickets")

    def to_dict(self):
        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "priority": self.priority,
            "category": self.category,
            "summary": self.summary,
            "assigned_to": self.assigned_to,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RefundRequest(Base):
    __tablename__ = "refund_requests"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    order_id = Column(String, ForeignKey("orders.id"))
    customer_id = Column(String, ForeignKey("customers.id"))
    reason = Column(Text)
    amount = Column(Float)
    status = Column(String(20))  # pending, approved, rejected, processed
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    order = relationship("Order")
    customer = relationship("Customer")

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "customer_id": self.customer_id,
            "reason": self.reason,
            "amount": self.amount,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
