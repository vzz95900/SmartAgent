"""
WebSocket Chat endpoint — Real-time customer chat powered by the LangGraph agent.
"""

import json
import asyncio
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.database import SessionLocal
from backend.models import Customer, Conversation, Message
from backend.agents.graph import run_agent

router = APIRouter()

# Track active WebSocket connections
active_connections: dict[str, WebSocket] = {}


@router.websocket("/ws/chat/{customer_id}")
async def chat_websocket(websocket: WebSocket, customer_id: str):
    """
    WebSocket endpoint for customer chat.
    Handles real-time messaging with typing indicators.
    """
    await websocket.accept()
    active_connections[customer_id] = websocket

    db = SessionLocal()
    conversation = None
    chat_history = []

    try:
        # Verify customer exists
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            await websocket.send_json({
                "type": "error",
                "message": "Customer not found. Please select a valid customer profile.",
            })
            await websocket.close()
            return

        # Create or resume conversation
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.customer_id == customer_id,
                Conversation.status == "active",
            )
            .order_by(Conversation.started_at.desc())
            .first()
        )

        if not conversation:
            conversation = Conversation(
                id=str(uuid4()),
                customer_id=customer_id,
                channel="web_chat",
                status="active",
            )
            db.add(conversation)
            db.commit()

        # Load existing chat history for this conversation
        existing_messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation.id)
            .order_by(Message.created_at)
            .all()
        )
        chat_history = [
            {"role": msg.role, "content": msg.content}
            for msg in existing_messages
        ]

        # Send connection confirmation with history
        await websocket.send_json({
            "type": "connected",
            "conversation_id": conversation.id,
            "customer_name": customer.name,
            "history": [msg.to_dict() for msg in existing_messages],
        })

        # Message loop
        while True:
            # Wait for customer message
            data = await websocket.receive_text()
            message_data = json.loads(data)
            customer_message = message_data.get("message", "").strip()

            if not customer_message:
                continue

            # Check for satisfaction rating
            if message_data.get("type") == "rating":
                rating = message_data.get("rating", 0)
                if conversation and 1 <= rating <= 5:
                    conversation.satisfaction_score = rating
                    conversation.status = "resolved"
                    conversation.resolved_by = "agent"
                    conversation.resolved_at = datetime.utcnow()
                    db.commit()
                    await websocket.send_json({
                        "type": "rating_received",
                        "message": "Thank you for your feedback! 🌟",
                    })
                continue

            # Save customer message to DB
            customer_msg = Message(
                id=str(uuid4()),
                conversation_id=conversation.id,
                role="customer",
                content=customer_message,
            )
            db.add(customer_msg)
            db.commit()

            # Add to chat history
            chat_history.append({"role": "customer", "content": customer_message})

            # Send typing indicator
            await websocket.send_json({"type": "typing", "status": True})

            # Run the agent graph (async)
            try:
                result = await run_agent(
                    customer_id=customer_id,
                    conversation_id=conversation.id,
                    message=customer_message,
                    chat_history=chat_history,
                )

                agent_response = result["response"]

                # Save agent response to DB
                agent_msg = Message(
                    id=str(uuid4()),
                    conversation_id=conversation.id,
                    role="agent",
                    content=agent_response,
                    intent=result.get("intent"),
                    sentiment_score=result.get("sentiment_score"),
                )
                db.add(agent_msg)

                # Update customer message with intent and sentiment
                customer_msg.intent = result.get("intent")
                customer_msg.sentiment_score = result.get("sentiment_score")
                db.commit()

                # Add to chat history
                chat_history.append({"role": "agent", "content": agent_response})

                # Stop typing indicator and send response
                await websocket.send_json({"type": "typing", "status": False})
                await websocket.send_json({
                    "type": "agent_response",
                    "message": agent_response,
                    "intent": result.get("intent", "unknown"),
                    "sentiment": result.get("sentiment", "neutral"),
                    "action_taken": result.get("action_taken", ""),
                    "processing_time": result.get("processing_time", 0),
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                })

            except Exception as e:
                await websocket.send_json({"type": "typing", "status": False})
                error_response = (
                    "I'm experiencing a temporary issue. "
                    "Please try again in a moment, or I can connect you with a human agent. 🙏"
                )
                await websocket.send_json({
                    "type": "agent_response",
                    "message": error_response,
                    "intent": "error",
                    "sentiment": "neutral",
                    "action_taken": "error_fallback",
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WebSocket error for customer {customer_id}: {e}")
    finally:
        # Cleanup
        active_connections.pop(customer_id, None)
        db.close()
