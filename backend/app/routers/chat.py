from fastapi import APIRouter, HTTPException

from app.models import ChatMessageOut, ChatRequest, ChatResponse, ChatSessionOut
from app.services.chat_service import (
    delete_session,
    get_session_messages,
    handle_chat_query,
    list_sessions,
)

router = APIRouter(prefix="/api/chat", tags=["Chatbot RAG"])


@router.post("", response_model=ChatResponse)
async def send_chat_message(payload: ChatRequest):
    return await handle_chat_query(
        message=payload.message,
        session_id=payload.session_id,
        currency_filter=payload.currency_filter,
        history=[h.model_dump() for h in payload.history],
    )


@router.get("/sessions", response_model=list[ChatSessionOut])
def get_chat_sessions():
    return list_sessions()


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageOut])
def get_chat_history(session_id: str):
    return get_session_messages(session_id)


@router.delete("/sessions/{session_id}")
def remove_chat_session(session_id: str):
    deleted = delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session tidak ditemukan")
    return {"status": "deleted", "session_id": session_id}
