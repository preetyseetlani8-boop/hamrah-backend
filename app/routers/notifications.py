from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import DeviceToken
from app.schemas import TokenRequest
from app.services.fcm_service import send_notification
from app import oauth2

router = APIRouter()


# Save token — supports both /save-token and /update-fcm-token
@router.post("/save-token")
@router.post("/update-fcm-token")
@router.post("/users/save-token")
def save_token(
    data: TokenRequest,
    db: Session = Depends(get_db),
    current_user=Depends(oauth2.get_current_user)
):
    token_value = data.get_token()

    if not token_value:
        return {"message": "No token provided"}

    # Remove same token from ALL other users (same phone, different account)
    db.query(DeviceToken).filter(
        DeviceToken.token == token_value,
        DeviceToken.user_id != current_user.id
    ).delete()

    # Save token for current user if not exists
    existing = db.query(DeviceToken).filter(
        DeviceToken.user_id == current_user.id,
        DeviceToken.token == token_value
    ).first()

    if not existing:
        db.add(DeviceToken(user_id=current_user.id, token=token_value))

    db.commit()
    return {"message": "Token saved successfully"}


# Test notification
@router.post("/test-notify")
def test_notify(
    user_id: int,
    db: Session = Depends(get_db)
):
    tokens = db.query(DeviceToken).filter(DeviceToken.user_id == user_id).all()
    token_list = [t.token for t in tokens]

    if not token_list:
        return {"message": "No tokens found for user"}

    try:
        send_notification(token_list, "Test", "Hello from backend")
        return {"message": "Notification sent"}
    except Exception as e:
        return {"message": f"Notification skipped: {e}"}
@router.delete("/clear-tokens")
def clear_tokens(db: Session = Depends(get_db)):
    db.query(DeviceToken).delete()
    db.commit()
    return {"message": "All tokens cleared"}