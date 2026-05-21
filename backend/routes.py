import secrets
import os
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .database import SessionLocal
from .models import AccountLock, AuditLog, Location, LoginAttempt, Order, SKU, TokenSession, User
from .security import hash_token, token_expired, token_expiry, verify_password

router = APIRouter()
TOKEN_TTL_SECONDS = int(os.getenv("WMS_TOKEN_TTL_SECONDS", "3600"))
REFRESH_TOKEN_TTL_SECONDS = int(os.getenv("WMS_REFRESH_TOKEN_TTL_SECONDS", "86400"))
LOGIN_ATTEMPT_WINDOW_SECONDS = int(os.getenv("WMS_LOGIN_ATTEMPT_WINDOW_SECONDS", "300"))
MAX_LOGIN_ATTEMPTS = int(os.getenv("WMS_MAX_LOGIN_ATTEMPTS", "5"))
LOCKOUT_SECONDS = int(os.getenv("WMS_LOCKOUT_SECONDS", "900"))


class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


def client_ip(request: Request) -> str | None:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client:
        return request.client.host
    return None


def audit_log(
    db: Session,
    action: str,
    status: str,
    request: Request,
    actor_username: str | None = None,
    actor_role: str | None = None,
    target: str | None = None,
    details: str | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_username=actor_username,
            actor_role=actor_role,
            action=action,
            target=target,
            status=status,
            details=details,
            ip_address=client_ip(request),
        )
    )
    db.commit()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(authorization: str = Header(default=None), db: Session = Depends(get_db)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")

    token = authorization.split(" ", 1)[1].strip()
    token_hash = hash_token(token)
    token_session = (
        db.query(TokenSession)
        .filter_by(access_token_hash=token_hash)
        .first()
    )
    if not token_session or token_session.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    if token_expired(token_session.access_expires_at):
        token_session.revoked_at = token_expiry(0)
        db.commit()
        raise HTTPException(status_code=401, detail="Token expired")

    user = db.query(User).filter_by(id=token_session.user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User no longer exists")
    return user


def require_roles(*roles):
    def dependency(user: User = Depends(get_current_user)):
        if user.role not in roles:
            raise HTTPException(status_code=403, detail=f"Role '{user.role}' is not allowed for this action")
        return user

    return dependency


@router.post("/auth/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    now = datetime.utcnow()
    lock = db.query(AccountLock).filter_by(username=payload.username).first()
    if lock and lock.locked_until > now:
        audit_log(
            db,
            action="auth.login",
            status="denied",
            request=request,
            actor_username=payload.username,
            target="login",
            details=f"Account locked until {lock.locked_until.isoformat()}",
        )
        raise HTTPException(status_code=423, detail="Account is temporarily locked. Try again later.")

    if lock and lock.locked_until <= now:
        db.delete(lock)
        db.commit()

    user = db.query(User).filter_by(username=payload.username).first()
    if not user or not verify_password(payload.password, user.password):
        db.add(
            LoginAttempt(
                username=payload.username,
                success=0,
                ip_address=client_ip(request),
            )
        )
        db.commit()

        window_start = now - timedelta(seconds=LOGIN_ATTEMPT_WINDOW_SECONDS)
        failed_attempts = (
            db.query(LoginAttempt)
            .filter(LoginAttempt.username == payload.username)
            .filter(LoginAttempt.success == 0)
            .filter(LoginAttempt.created_at >= window_start)
            .count()
        )

        if failed_attempts >= MAX_LOGIN_ATTEMPTS:
            existing_lock = db.query(AccountLock).filter_by(username=payload.username).first()
            lock_until = now + timedelta(seconds=LOCKOUT_SECONDS)
            if existing_lock:
                existing_lock.locked_until = lock_until
                existing_lock.reason = "Too many failed login attempts"
            else:
                db.add(
                    AccountLock(
                        username=payload.username,
                        locked_until=lock_until,
                        reason="Too many failed login attempts",
                    )
                )
            db.commit()

        audit_log(
            db,
            action="auth.login",
            status="failed",
            request=request,
            actor_username=payload.username,
            target="login",
            details="Invalid username or password",
        )
        raise HTTPException(status_code=401, detail="Invalid username or password")

    db.add(
        LoginAttempt(
            username=payload.username,
            success=1,
            ip_address=client_ip(request),
        )
    )
    db.query(AccountLock).filter_by(username=payload.username).delete()
    db.commit()

    access_token = secrets.token_urlsafe(32)
    refresh_token = secrets.token_urlsafe(48)
    access_expires_at = token_expiry(TOKEN_TTL_SECONDS)
    refresh_expires_at = token_expiry(REFRESH_TOKEN_TTL_SECONDS)

    token_session = TokenSession(
        user_id=user.id,
        access_token_hash=hash_token(access_token),
        refresh_token_hash=hash_token(refresh_token),
        access_expires_at=access_expires_at,
        refresh_expires_at=refresh_expires_at,
    )
    db.add(token_session)
    db.commit()

    audit_log(
        db,
        action="auth.login",
        status="success",
        request=request,
        actor_username=user.username,
        actor_role=user.role,
        target="login",
        details="Login successful",
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "role": user.role,
        "username": user.username,
        "expires_in": TOKEN_TTL_SECONDS,
        "expires_at": access_expires_at.isoformat(),
        "refresh_expires_in": REFRESH_TOKEN_TTL_SECONDS,
        "refresh_expires_at": refresh_expires_at.isoformat(),
    }


@router.post("/auth/refresh")
def refresh_token(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    refresh_hash = hash_token(payload.refresh_token)
    token_session = db.query(TokenSession).filter_by(refresh_token_hash=refresh_hash).first()

    if not token_session or token_session.revoked_at is not None:
        audit_log(
            db,
            action="auth.refresh",
            status="failed",
            request=request,
            target="refresh",
            details="Invalid refresh token",
        )
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    if token_expired(token_session.refresh_expires_at):
        token_session.revoked_at = token_expiry(0)
        db.commit()
        audit_log(
            db,
            action="auth.refresh",
            status="failed",
            request=request,
            target="refresh",
            details="Refresh token expired",
        )
        raise HTTPException(status_code=401, detail="Refresh token expired")

    user = db.query(User).filter_by(id=token_session.user_id).first()
    if not user:
        token_session.revoked_at = token_expiry(0)
        db.commit()
        audit_log(
            db,
            action="auth.refresh",
            status="failed",
            request=request,
            target="refresh",
            details="User no longer exists",
        )
        raise HTTPException(status_code=401, detail="User no longer exists")

    new_access_token = secrets.token_urlsafe(32)
    new_refresh_token = secrets.token_urlsafe(48)
    new_access_expires_at = token_expiry(TOKEN_TTL_SECONDS)
    new_refresh_expires_at = token_expiry(REFRESH_TOKEN_TTL_SECONDS)

    token_session.access_token_hash = hash_token(new_access_token)
    token_session.refresh_token_hash = hash_token(new_refresh_token)
    token_session.access_expires_at = new_access_expires_at
    token_session.refresh_expires_at = new_refresh_expires_at
    db.commit()

    audit_log(
        db,
        action="auth.refresh",
        status="success",
        request=request,
        actor_username=user.username,
        actor_role=user.role,
        target="refresh",
        details="Token rotation successful",
    )

    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
        "role": user.role,
        "username": user.username,
        "expires_in": TOKEN_TTL_SECONDS,
        "expires_at": new_access_expires_at.isoformat(),
        "refresh_expires_in": REFRESH_TOKEN_TTL_SECONDS,
        "refresh_expires_at": new_refresh_expires_at.isoformat(),
    }


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)):
    return {"username": user.username, "role": user.role}


@router.post("/auth/logout")
def logout(authorization: str = Header(default=None), request: Request = None, db: Session = Depends(get_db)):
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()
        token_session = db.query(TokenSession).filter_by(access_token_hash=hash_token(token)).first()
        if token_session and token_session.revoked_at is None:
            token_session.revoked_at = token_expiry(0)
            db.commit()
            actor = db.query(User).filter_by(id=token_session.user_id).first()
            if request is not None:
                audit_log(
                    db,
                    action="auth.logout",
                    status="success",
                    request=request,
                    actor_username=actor.username if actor else None,
                    actor_role=actor.role if actor else None,
                    target="logout",
                    details="Session revoked",
                )
    return {"message": "Logged out"}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 100,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(max(1, min(limit, 500))).all()
    return [
        {
            "id": row.id,
            "actor_username": row.actor_username,
            "actor_role": row.actor_role,
            "action": row.action,
            "target": row.target,
            "status": row.status,
            "details": row.details,
            "ip_address": row.ip_address,
            "created_at": row.created_at,
        }
        for row in rows
    ]

@router.post("/receive")
def receive_shipment(
    sku_name: str,
    quantity: int,
    location_name: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("receiver", "admin")),
):
    if quantity <= 0:
        raise HTTPException(status_code=400, detail="Quantity must be greater than zero")
    if not sku_name.strip() or not location_name.strip():
        raise HTTPException(status_code=400, detail="SKU and location are required")

    location = db.query(Location).filter_by(name=location_name).first()
    if not location:
        location = Location(name=location_name)
        db.add(location)
        db.commit()
        db.refresh(location)
    sku = db.query(SKU).filter_by(name=sku_name).first()
    if not sku:
        sku = SKU(name=sku_name, quantity=quantity, location_id=location.id)
        db.add(sku)
    else:
        sku.quantity += quantity
        sku.location_id = location.id
    db.commit()
    audit_log(
        db,
        action="wms.receive",
        status="success",
        request=request,
        actor_username=user.username,
        actor_role=user.role,
        target=sku.name,
        details=f"quantity={quantity}, location={location.name}",
    )
    return {
        "message": "Shipment received",
        "sku": sku.name,
        "quantity": sku.quantity,
        "location": location.name,
        "performed_by": user.username,
    }

@router.get("/inventory")
def get_inventory(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    skus = db.query(SKU).all()
    return [{"sku": s.name, "quantity": s.quantity, "location": s.location.name if s.location else None} for s in skus]

@router.post("/order")
def create_order(
    sku_name: str,
    quantity: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("receiver", "admin")),
):
    if quantity <= 0:
        raise HTTPException(status_code=400, detail="Quantity must be greater than zero")

    sku = db.query(SKU).filter_by(name=sku_name).first()
    if not sku or sku.quantity < quantity:
        raise HTTPException(status_code=400, detail="Insufficient inventory")
    order = Order(sku_id=sku.id, quantity=quantity, status="pending")
    db.add(order)
    db.commit()
    db.refresh(order)
    audit_log(
        db,
        action="wms.order.create",
        status="success",
        request=request,
        actor_username=user.username,
        actor_role=user.role,
        target=str(order.id),
        details=f"sku={sku.name}, quantity={order.quantity}",
    )
    return {"order_id": order.id, "sku": sku.name, "quantity": order.quantity, "status": order.status}

@router.get("/orders")
def list_orders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    orders = db.query(Order).all()
    return [
        {
            "order_id": order.id,
            "sku": order.sku.name,
            "quantity": order.quantity,
            "status": order.status,
            "created_at": order.created_at,
        }
        for order in orders
    ]

@router.get("/pick-list/{order_id}")
def get_pick_list(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("picker", "shipper", "admin")),
):
    order = db.query(Order).filter_by(id=order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    return {
        "order_id": order.id,
        "status": order.status,
        "pick_lines": [
            {
                "sku": order.sku.name,
                "quantity": order.quantity,
                "from_location": order.sku.location.name if order.sku.location else None,
            }
        ],
    }

@router.post("/pick")
def pick_order(
    order_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("picker", "admin")),
):
    order = db.query(Order).filter_by(id=order_id).first()
    if not order or order.status != "pending":
        raise HTTPException(status_code=404, detail="Order not found or already picked")
    sku = db.query(SKU).filter_by(id=order.sku_id).first()
    if sku.quantity < order.quantity:
        raise HTTPException(status_code=400, detail="Insufficient inventory to pick")
    sku.quantity -= order.quantity
    order.status = "picked"
    db.commit()
    audit_log(
        db,
        action="wms.order.pick",
        status="success",
        request=request,
        actor_username=user.username,
        actor_role=user.role,
        target=str(order.id),
        details=f"sku={sku.name}, quantity={order.quantity}",
    )
    return {"order_id": order.id, "status": order.status}

@router.post("/ship")
def ship_order(
    order_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("shipper", "admin")),
):
    order = db.query(Order).filter_by(id=order_id).first()
    if not order or order.status != "picked":
        raise HTTPException(status_code=404, detail="Order not found or not picked")
    order.status = "shipped"
    db.commit()
    audit_log(
        db,
        action="wms.order.ship",
        status="success",
        request=request,
        actor_username=user.username,
        actor_role=user.role,
        target=str(order.id),
        details="Order shipped",
    )
    return {"order_id": order.id, "status": order.status}
