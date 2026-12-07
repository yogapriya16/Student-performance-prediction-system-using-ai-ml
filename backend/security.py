"""JWT authentication, RBAC guards, and rule-based + Isolation Forest login anomaly detection."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable

import joblib
import jwt
import numpy as np
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sklearn.ensemble import IsolationForest
from sqlalchemy.orm import Session

from backend.academic_calc import get_security_rule
from backend.config import (
    FRAUD_ISOLATION_FOREST_PATH,
    JWT_ALGORITHM,
    JWT_EXPIRE_MINUTES,
    JWT_SECRET_KEY,
)
from backend.database import get_db
from backend.models import LoginHistory, SecurityAlert, User

bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(user: User, session_id: str | None = None) -> tuple[str, str]:
    sid = session_id or str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "sid": sid,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=JWT_EXPIRE_MINUTES)).timestamp()),
    }
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return token, sid


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session token expired. Please log in again.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication credentials required.")
    payload = decode_access_token(credentials.credentials)
    user_id = int(payload.get("sub", 0))
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or not found.")
    return user


def require_roles(*roles: str) -> Callable:
    def _role_guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role: {', '.join(roles)}.",
            )
        return current_user
    return _role_guard


def parse_user_agent(user_agent: str) -> dict[str, str]:
    ua = (user_agent or "").lower()
    if "python" in ua or "curl" in ua or "bot" in ua:
        device_type = "Scripted / Automated Client"
    elif "mobile" in ua or "android" in ua or "iphone" in ua:
        device_type = "Mobile"
    elif "tablet" in ua or "ipad" in ua:
        device_type = "Tablet"
    else:
        device_type = "Desktop"

    if "edg/" in ua:
        browser = "Edge"
    elif "chrome" in ua:
        browser = "Chrome"
    elif "firefox" in ua:
        browser = "Firefox"
    elif "safari" in ua:
        browser = "Safari"
    elif "python" in ua or "httpx" in ua:
        browser = "API/Python Client"
    else:
        browser = "Unknown Browser"

    if "windows" in ua:
        os_name = "Windows"
    elif "mac os" in ua or "macintosh" in ua:
        os_name = "macOS"
    elif "linux" in ua:
        os_name = "Linux"
    elif "android" in ua:
        os_name = "Android"
    elif "iphone" in ua or "ipad" in ua:
        os_name = "iOS"
    else:
        os_name = "Unknown OS"

    return {"device_type": device_type, "browser": browser, "os_name": os_name}


def extract_client_meta(request: Request, client_location: str | None = None) -> dict:
    forwarded = request.headers.get("x-forwarded-for")
    ip_address = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "127.0.0.1")
    ua = request.headers.get("user-agent", "Unknown")
    parsed = parse_user_agent(ua)
    now = datetime.now(timezone.utc)
    location = client_location or ("Localhost / Campus Intranet" if ip_address in {"127.0.0.1", "::1", "testclient"} or ip_address.startswith("192.168.") or ip_address.startswith("10.") else f"External IP ({ip_address})")
    return {
        "ip_address": ip_address,
        "user_agent": ua[:300],
        "device_type": parsed["device_type"],
        "browser": parsed["browser"],
        "os_name": parsed["os_name"],
        "location_label": location,
        "login_hour": now.hour,
    }


def _train_or_score_isolation_forest(db: Session, feature_vec: list[float], min_samples: int) -> float | None:
    """Optionally score login event via Isolation Forest when sufficient historical records exist."""
    history = db.query(LoginHistory).order_by(LoginHistory.id.desc()).limit(250).all()
    if len(history) < min_samples:
        return None

    rows = []
    for h in history:
        rows.append([
            float(h.login_hour or 12),
            1.0 if h.success else 0.0,
            1.0 if (h.ip_address in {"127.0.0.1", "::1", "testclient"} or str(h.ip_address).startswith(("192.168.", "10."))) else 0.0,
            1.0 if "Automated" in (h.device_type or "") else 0.0,
        ])
    X = np.asarray(rows, dtype=float)
    iso = IsolationForest(contamination=0.1, random_state=42)
    iso.fit(X)
    joblib.dump(iso, FRAUD_ISOLATION_FOREST_PATH)

    raw_score = float(iso.decision_function(np.asarray([feature_vec], dtype=float))[0])
    # Convert decision_function (negative = more anomalous) to 0..1 risk probability
    anomaly_prob = float(np.clip(0.5 - raw_score, 0.0, 1.0))
    return round(anomaly_prob, 3)


def evaluate_login_and_record(
    db: Session,
    user: User | None,
    username_attempted: str,
    success: bool,
    failure_reason: str | None,
    meta: dict,
    session_token_id: str | None = None,
    simulated_hour: int | None = None,
) -> tuple[LoginHistory, SecurityAlert | None]:
    """Record login attempt, run rule-based + optional Isolation Forest anomaly checks, and flag suspicious activity."""
    sec_rule = get_security_rule(db)
    login_hour = simulated_hour if simulated_hour is not None else int(meta["login_hour"])
    reasons: list[str] = []
    risk_score = 0.05

    now = datetime.now(timezone.utc)
    recent_window = now - timedelta(minutes=15)

    # Rule 1: Multiple / repeated failed attempts in last 15 mins
    recent_failures = (
        db.query(LoginHistory)
        .filter(
            LoginHistory.username_attempted == username_attempted,
            LoginHistory.success.is_(False),
            LoginHistory.created_at >= recent_window,
        )
        .count()
    )
    if not success:
        recent_failures += 1
    if recent_failures >= 3:
        risk_score += 0.35
        reasons.append(f"Repeated failed login attempts ({recent_failures} within 15 minutes)")

    # Rule 2: Unusual login hour (e.g., 00:00 - 05:00)
    unusual_start = int(sec_rule.get("unusual_hour_start", 0))
    unusual_end = int(sec_rule.get("unusual_hour_end", 5))
    if unusual_start <= login_hour <= unusual_end:
        risk_score += 0.25
        reasons.append(f"Unusual login hour ({login_hour:02d}:00 UTC)")

    # Rule 3: Unrecognized IP or Device for known user (only if user has prior successful logins)
    if user:
        prior_logins = (
            db.query(LoginHistory)
            .filter(LoginHistory.user_id == user.id, LoginHistory.success.is_(True))
            .order_by(LoginHistory.id.desc())
            .limit(20)
            .all()
        )
        if prior_logins:
            known_ips = {p.ip_address for p in prior_logins}
            known_browsers = {(p.browser, p.os_name) for p in prior_logins}
            if meta["ip_address"] not in known_ips:
                risk_score += 0.22
                reasons.append(f"New / unrecognized IP address ({meta['ip_address']})")
            if (meta["browser"], meta["os_name"]) not in known_browsers:
                risk_score += 0.20
                reasons.append(f"Unrecognized device/browser ({meta['browser']} on {meta['os_name']})")

        # Rule 4: Multiple simultaneous active sessions from different IPs
        active_sessions = (
            db.query(LoginHistory)
            .filter(
                LoginHistory.user_id == user.id,
                LoginHistory.is_active_session.is_(True),
                LoginHistory.ip_address != meta["ip_address"],
            )
            .count()
        )
        if active_sessions > 0:
            risk_score += 0.28
            reasons.append("Simultaneous active session detected from a different IP address")

    # Rule 5: Automated / suspicious user-agent or known suspicious IP ranges
    if "Automated" in meta["device_type"] or "Scripted" in meta["device_type"]:
        # Ignore internal automated testclient unless explicitly unusual
        if meta["ip_address"] not in {"127.0.0.1", "::1", "testclient"}:
            risk_score += 0.30
            reasons.append("Non-browser / automated client user-agent detected")

    if meta["ip_address"].startswith(("185.220.", "45.142.")):
        risk_score += 0.35
        reasons.append(f"Suspicious external IP range ({meta['ip_address']})")

    # Optional Isolation Forest augmentation
    is_local_ip = 1.0 if (meta["ip_address"] in {"127.0.0.1", "::1", "testclient"} or meta["ip_address"].startswith(("192.168.", "10."))) else 0.0
    iso_score = _train_or_score_isolation_forest(
        db,
        [float(login_hour), 1.0 if success else 0.0, is_local_ip, 1.0 if "Scripted" in meta["device_type"] else 0.0],
        int(sec_rule.get("isolation_forest_min_samples", 20)),
    )
    if iso_score is not None and iso_score >= 0.65 and reasons:
        risk_score = min(0.99, max(risk_score, iso_score))
        reasons.append(f"Isolation Forest anomaly score elevated ({iso_score:.2f})")

    risk_score = round(min(risk_score, 0.99), 2)
    is_suspicious = len(reasons) >= 2 or risk_score >= 0.55

    lh = LoginHistory(
        user_id=user.id if user else None,
        username_attempted=username_attempted,
        success=success,
        failure_reason=failure_reason,
        ip_address=meta["ip_address"],
        user_agent=meta["user_agent"],
        device_type=meta["device_type"],
        browser=meta["browser"],
        os_name=meta["os_name"],
        location_label=meta["location_label"],
        login_hour=login_hour,
        session_token_id=session_token_id,
        is_active_session=bool(success and session_token_id),
        risk_score=risk_score,
        is_suspicious=is_suspicious,
    )
    db.add(lh)
    db.commit()
    db.refresh(lh)

    alert = None
    if is_suspicious:
        severity = "High" if risk_score >= 0.75 else "Medium"
        alert_type = "Repeated Failed Attempts" if recent_failures >= 3 else "Unusual Login Pattern"
        alert = SecurityAlert(
            login_history_id=lh.id,
            user_id=user.id if user else None,
            alert_type=alert_type,
            severity=severity,
            description=(
                f"Suspicious activity requiring review for account '{username_attempted}' "
                f"from IP {meta['ip_address']} ({meta['browser']} / {meta['os_name']}). "
                "Flagged for administrator review — not automatically classified as confirmed fraud."
            ),
            anomaly_reasons_json=json.dumps(reasons),
            status="Open",
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)

    return lh, alert
