"""
Ticket database tools — Functions for escalation ticket management.
"""

from sqlalchemy.orm import Session
from backend.models import Ticket


def create_ticket(
    db: Session,
    conversation_id: str,
    priority: str,
    category: str,
    summary: str,
) -> Ticket:
    """Create an escalation ticket."""
    ticket = Ticket(
        conversation_id=conversation_id,
        priority=priority,
        category=category,
        summary=summary,
        status="open",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def assign_ticket(db: Session, ticket_id: str, agent_name: str) -> Ticket | None:
    """Assign a ticket to a human agent."""
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if ticket:
        ticket.assigned_to = agent_name
        ticket.status = "in_progress"
        db.commit()
        db.refresh(ticket)
    return ticket


def update_ticket_status(db: Session, ticket_id: str, status: str) -> Ticket | None:
    """Update a ticket's status."""
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if ticket:
        ticket.status = status
        db.commit()
        db.refresh(ticket)
    return ticket
