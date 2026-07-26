"""
Admin Dashboard REST API endpoints.
Provides analytics, conversation logs, ticket management, and customer data.
"""

from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.database import get_db
from backend.models import (
    Customer, Conversation, Message, Ticket, Order, RefundRequest
)

router = APIRouter(prefix="/api/admin")


# ─── Request/Response Models ──────────────────────────────────────

class TicketUpdate(BaseModel):
    assigned_to: str | None = None
    status: str | None = None


# ─── Stats ──────────────────────────────────────────────────────

@router.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get overall dashboard statistics."""
    total_conversations = db.query(Conversation).count()

    resolved_conversations = db.query(Conversation).filter(
        Conversation.status == "resolved"
    ).count()

    auto_resolved = db.query(Conversation).filter(
        Conversation.status == "resolved",
        Conversation.resolved_by == "agent",
    ).count()

    resolution_rate = (
        round((auto_resolved / resolved_conversations) * 100, 1)
        if resolved_conversations > 0 else 0
    )

    # Average satisfaction score
    avg_satisfaction = db.query(func.avg(Conversation.satisfaction_score)).filter(
        Conversation.satisfaction_score.isnot(None)
    ).scalar()

    # Average resolution time (in minutes)
    resolved_convos = db.query(Conversation).filter(
        Conversation.resolved_at.isnot(None),
        Conversation.started_at.isnot(None),
    ).all()

    avg_resolution_time = 0
    if resolved_convos:
        total_time = sum(
            (c.resolved_at - c.started_at).total_seconds() / 60
            for c in resolved_convos
        )
        avg_resolution_time = round(total_time / len(resolved_convos), 1)

    # Active tickets
    active_tickets = db.query(Ticket).filter(
        Ticket.status.in_(["open", "in_progress"])
    ).count()

    # Today's conversations
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    today_conversations = db.query(Conversation).filter(
        Conversation.started_at >= today
    ).count()

    return {
        "total_conversations": total_conversations,
        "resolved_conversations": resolved_conversations,
        "auto_resolution_rate": resolution_rate,
        "avg_satisfaction": round(float(avg_satisfaction), 1) if avg_satisfaction else 0,
        "avg_resolution_time_minutes": avg_resolution_time,
        "active_tickets": active_tickets,
        "today_conversations": today_conversations,
    }


# ─── Conversations ──────────────────────────────────────────────

@router.get("/conversations")
async def get_conversations(
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """List conversations with optional status filter."""
    query = db.query(Conversation).order_by(Conversation.started_at.desc())

    if status:
        query = query.filter(Conversation.status == status)

    conversations = query.offset(offset).limit(limit).all()
    total = query.count()

    return {
        "conversations": [c.to_dict() for c in conversations],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/conversations/{conversation_id}")
async def get_conversation_detail(
    conversation_id: str,
    db: Session = Depends(get_db),
):
    """Get a single conversation with all messages."""
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id
    ).first()

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
        .all()
    )

    return {
        "conversation": conversation.to_dict(),
        "messages": [m.to_dict() for m in messages],
    }


# ─── Tickets ──────────────────────────────────────────────────────

@router.get("/tickets")
async def get_tickets(
    status: str | None = None,
    db: Session = Depends(get_db),
):
    """List escalation tickets."""
    query = db.query(Ticket).order_by(
        # Priority order: critical > high > medium > low
        func.case(
            (Ticket.priority == "critical", 0),
            (Ticket.priority == "high", 1),
            (Ticket.priority == "medium", 2),
            else_=3,
        ),
        Ticket.created_at.desc(),
    )

    if status:
        query = query.filter(Ticket.status == status)

    tickets = query.all()

    return {
        "tickets": [t.to_dict() for t in tickets],
        "total": len(tickets),
    }


@router.patch("/tickets/{ticket_id}")
async def update_ticket(
    ticket_id: str,
    update: TicketUpdate,
    db: Session = Depends(get_db),
):
    """Update a ticket (assign or change status)."""
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if update.assigned_to is not None:
        ticket.assigned_to = update.assigned_to
        if ticket.status == "open":
            ticket.status = "in_progress"

    if update.status is not None:
        ticket.status = update.status

    db.commit()
    db.refresh(ticket)

    return {"ticket": ticket.to_dict()}


# ─── Analytics ──────────────────────────────────────────────────

@router.get("/analytics/intents")
async def get_intent_analytics(db: Session = Depends(get_db)):
    """Get intent distribution breakdown."""
    results = (
        db.query(Message.intent, func.count(Message.id))
        .filter(
            Message.intent.isnot(None),
            Message.role == "customer",
        )
        .group_by(Message.intent)
        .all()
    )

    intent_data = {}
    total = sum(count for _, count in results)
    for intent, count in results:
        intent_data[intent] = {
            "count": count,
            "percentage": round((count / total) * 100, 1) if total > 0 else 0,
        }

    return {
        "intents": intent_data,
        "total_messages": total,
    }


@router.get("/analytics/sentiment")
async def get_sentiment_analytics(db: Session = Depends(get_db)):
    """Get sentiment trends over time."""
    # Get messages from the last 7 days
    week_ago = datetime.utcnow() - timedelta(days=7)

    messages = (
        db.query(Message)
        .filter(
            Message.role == "customer",
            Message.sentiment_score.isnot(None),
            Message.created_at >= week_ago,
        )
        .order_by(Message.created_at)
        .all()
    )

    # Group by day
    daily_sentiment = {}
    for msg in messages:
        day = msg.created_at.strftime("%Y-%m-%d")
        if day not in daily_sentiment:
            daily_sentiment[day] = {"scores": [], "count": 0}
        daily_sentiment[day]["scores"].append(msg.sentiment_score)
        daily_sentiment[day]["count"] += 1

    trend = []
    for day, data in sorted(daily_sentiment.items()):
        avg_score = sum(data["scores"]) / len(data["scores"]) if data["scores"] else 0
        trend.append({
            "date": day,
            "avg_sentiment": round(avg_score, 3),
            "message_count": data["count"],
        })

    return {"trend": trend}


@router.get("/analytics/resolution-rate")
async def get_resolution_analytics(db: Session = Depends(get_db)):
    """Get auto vs human resolution rate over time."""
    week_ago = datetime.utcnow() - timedelta(days=7)

    conversations = (
        db.query(Conversation)
        .filter(
            Conversation.status.in_(["resolved", "escalated"]),
            Conversation.started_at >= week_ago,
        )
        .all()
    )

    daily_data = {}
    for conv in conversations:
        day = conv.started_at.strftime("%Y-%m-%d")
        if day not in daily_data:
            daily_data[day] = {"auto": 0, "human": 0, "escalated": 0}

        if conv.resolved_by == "agent":
            daily_data[day]["auto"] += 1
        elif conv.resolved_by == "human":
            daily_data[day]["human"] += 1
        elif conv.status == "escalated":
            daily_data[day]["escalated"] += 1

    trend = []
    for day, data in sorted(daily_data.items()):
        total = data["auto"] + data["human"] + data["escalated"]
        trend.append({
            "date": day,
            "auto_resolved": data["auto"],
            "human_resolved": data["human"],
            "escalated": data["escalated"],
            "auto_rate": round((data["auto"] / total) * 100, 1) if total > 0 else 0,
        })

    return {"trend": trend}


# ─── Customers ──────────────────────────────────────────────────

@router.get("/customers")
async def get_customers(db: Session = Depends(get_db)):
    """List all customers (for chat UI dropdown)."""
    customers = db.query(Customer).order_by(Customer.name).all()
    return {
        "customers": [c.to_dict() for c in customers],
    }
