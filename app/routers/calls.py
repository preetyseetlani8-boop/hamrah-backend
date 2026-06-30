from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from .. import models, database, oauth2
from firebase_admin import messaging
import json
from typing import Dict, List

router = APIRouter(prefix="/calls", tags=["Calls"])

# ── WebRTC Signaling Room Manager ──────────────────────────────────────────────
class SignalingRoom:
    """Holds up to 2 peers (driver + passenger) per ride."""

    def __init__(self):
        # ride_id → list of (user_id, websocket)
        self._rooms: Dict[int, List[tuple]] = {}

    async def join(self, ride_id: int, user_id: int, ws: WebSocket):
        if ride_id not in self._rooms:
            self._rooms[ride_id] = []
        self._rooms[ride_id].append((user_id, ws))
        # Notify the new peer whether there's already someone waiting
        if len(self._rooms[ride_id]) > 1:
            await ws.send_json({"type": "peer_ready"})
        else:
            await ws.send_json({"type": "waiting_for_peer"})

    def leave(self, ride_id: int, ws: WebSocket):
        if ride_id not in self._rooms:
            return
        self._rooms[ride_id] = [(uid, w) for uid, w in self._rooms[ride_id] if w != ws]
        if not self._rooms[ride_id]:
            del self._rooms[ride_id]

    async def relay(self, ride_id: int, sender_ws: WebSocket, message: dict):
        """Forward the signaling message to all OTHER peers in the room."""
        if ride_id not in self._rooms:
            return
        for uid, ws in self._rooms[ride_id]:
            if ws != sender_ws:
                try:
                    await ws.send_json(message)
                except Exception:
                    pass


signaling_room = SignalingRoom()


# ── WebSocket Signaling Endpoint ───────────────────────────────────────────────
@router.websocket("/ws/{ride_id}")
async def call_signaling_ws(websocket: WebSocket, ride_id: int):
    """
    WebRTC signaling relay.
    Clients send JSON messages of the form:
      { "type": "offer"|"answer"|"ice_candidate"|"hangup", ... }
    The server relays them to the other peer in the same ride room.
    """
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008)
        return

    try:
        token_data = oauth2.verify_access_token(
            token,
            HTTPException(status_code=403, detail="Invalid token")
        )
        user_id = token_data.id
    except Exception:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    await signaling_room.join(ride_id, user_id, websocket)
    print(f"[CALL-WS] User {user_id} joined signaling room for ride {ride_id}")

    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            print(f"[CALL-WS] Relay {data.get('type')} from user {user_id}")
            await signaling_room.relay(ride_id, websocket, data)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[CALL-WS] Error: {e}")
    finally:
        signaling_room.leave(ride_id, websocket)
        # Notify the other peer that the call ended
        try:
            await signaling_room.relay(ride_id, websocket, {"type": "hangup"})
        except Exception:
            pass
        print(f"[CALL-WS] User {user_id} left signaling room for ride {ride_id}")


# ── FCM Call Notification ──────────────────────────────────────────────────────
@router.post("/notify")
def notify_call(
    ride_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(oauth2.get_current_user),
):
    ride = db.query(models.Ride).filter(models.Ride.id == ride_id).first()
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found")

    is_driver = ride.driver_id == current_user.id

    if not is_driver:
        req = db.query(models.RideRequest).filter(
            models.RideRequest.ride_id == ride_id,
            models.RideRequest.passenger_id == current_user.id,
        ).first()
        if not req:
            raise HTTPException(status_code=403, detail="You are not part of this ride")

    caller_name = f"{current_user.first_name} {current_user.last_name}"

    if is_driver:
        accepted = db.query(models.RideRequest).filter(
            models.RideRequest.ride_id == ride_id,
            models.RideRequest.status.in_(["accepted", "picked_up", "riding"]),
        ).all()
        other_ids = [r.passenger_id for r in accepted]
    else:
        other_ids = [ride.driver_id]

    device_tokens = db.query(models.DeviceToken).filter(
        models.DeviceToken.user_id.in_(other_ids)
    ).all()

    token_list = [t.token for t in device_tokens]

    print("========== CALL NOTIFY DEBUG ==========")
    print("Current user:", current_user.id)
    print("Ride driver:", ride.driver_id)
    print("Is driver:", is_driver)
    print("Other user IDs:", other_ids)
    print("Token count:", len(token_list))
    print("=======================================")

    if token_list:
        message = messaging.MulticastMessage(
            notification=messaging.Notification(
                title="Incoming Call 📞",
                body=f"{caller_name} is calling you",
            ),
            data={
                "type": "incoming_call",
                "caller_name": caller_name,
                "ride_id": str(ride_id),
            },
            tokens=token_list,
        )
        try:
            response = messaging.send_each_for_multicast(message)
            print("[CALL] FCM response:", response.success_count, "success,", response.failure_count, "failed")
        except Exception as e:
            print(f"[CALL] FCM notification skipped: {e}")
    else:
        print("[CALL] No token found for receiver")

    return {"status": "notified", "ride_id": ride_id, "caller": caller_name}
# @router.post("/notify")
# def notify_call(
#     ride_id: int,
#     db: Session = Depends(database.get_db),
#     current_user: models.User = Depends(oauth2.get_current_user),
# ):
#     """
#     Send an FCM push notification to the other party to open the call screen.
#     The actual call is handled via WebSocket signaling + WebRTC on device.
#     """
#     ride = db.query(models.Ride).filter(models.Ride.id == ride_id).first()
#     if not ride:
#         raise HTTPException(status_code=404, detail="Ride not found")

#     is_driver = (ride.driver_id == current_user.id)

#     if not is_driver:
#         req = db.query(models.RideRequest).filter(
#             models.RideRequest.ride_id == ride_id,
#             models.RideRequest.passenger_id == current_user.id,
#         ).first()
#         if not req:
#             raise HTTPException(status_code=403, detail="You are not part of this ride")

#     caller_name = f"{current_user.first_name} {current_user.last_name}"

#     if is_driver:
#         accepted = db.query(models.RideRequest).filter(
#             models.RideRequest.ride_id == ride_id,
#             models.RideRequest.status.in_(["accepted", "picked_up"]),
#         ).all()
#         other_ids = [r.passenger_id for r in accepted]
#     else:
#         other_ids = [ride.driver_id]

#     device_tokens = db.query(models.DeviceToken).filter(
#         models.DeviceToken.user_id.in_(other_ids)
#     ).all()
#     token_list = [t.token for t in device_tokens]

#     if token_list:
#         message = messaging.MulticastMessage(
#             notification=messaging.Notification(
#                 title="Incoming Call \U0001f4de",
#                 body=f"{caller_name} is calling you",
#             ),
#             data={
#                 "type": "incoming_call",
#                 "caller_name": caller_name,
#                 "ride_id": str(ride_id),
#             },
#             tokens=token_list,
#         )
#         try:
#             messaging.send_each_for_multicast(message)
#         except Exception as e:
#             print(f"[CALL] FCM notification skipped: {e}")

#     return {"status": "notified", "ride_id": ride_id, "caller": caller_name}


@router.post("/accept")
def accept_call(
    ride_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(oauth2.get_current_user),
):
    """
    Endpoint to accept an incoming call.
    """
    ride = db.query(models.Ride).filter(models.Ride.id == ride_id).first()
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found")
    return {"status": "accepted", "ride_id": ride_id}
