import sqlite3
from pathlib import Path
from re import compile
from uuid import uuid4
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Query
from api.middleware.auth import get_current_user
from api.router.auth import hash_password, verify_password
from providers.database.repository import get_user_activity
from providers.database.history import HistoryModule, list_scan_history
from api.router.schema.history_schema import ScanHistoryResponse
from api.router.schema.user_schema import UserProfileUpdateBody
from providers.database.users import (
    get_user_password_hash,
    update_avatar,
    update_user_profile,
)
from scamLens import config

from api.middleware.limiter import RateLimitedRoute

router = APIRouter(route_class=RateLimitedRoute, prefix="/api/user", tags=["users"])

AVATARS_DIR = Path(config["paths"]["avatar"])
MAX_SIZE_BYTES = config["uploads"]["avatar_max_bytes"]

ALLOWED_SIGNATURES: list[tuple[bytes, str, str]] = [
    (b"\xff\xd8\xff", "jpg",  "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "png", "image/png"),
    (b"RIFF", "webp", "image/webp"),
    (b"GIF87a", "gif",  "image/gif"),
    (b"GIF89a", "gif",  "image/gif"),
]

_AVATAR_FILENAME_RE = compile(r"^\d+_[0-9a-f]{32}\.(jpg|png|webp|gif)$")

def _detect(data: bytes) -> tuple[str, str] | None:
    for magic, ext, mime in ALLOWED_SIGNATURES:
        if not data.startswith(magic):
            continue
        if ext == "webp" and data[8:12] != b"WEBP":
            continue
        return ext, mime
    return None

@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    activity = get_user_activity(user["id"])
    return {
        "name": user["name"],
        "email": user["email"],
        "avatar_url": user["avatar_url"],
        "plan": {
            "name": user["plan_name"],
            "label": user["plan_label"],
            "price": user["plan_price"] / 100,
        },
        "activity": activity,
    }

@router.patch("/me")
def update_me(body: UserProfileUpdateBody, user: dict = Depends(get_current_user)):
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    current_password = changes.pop("current_password", None)
    new_password = changes.pop("new_password", None)
    hashed_password = None

    if new_password is not None:
        stored_hash = get_user_password_hash(user["id"])
        if current_password is None or not stored_hash or not verify_password(current_password, stored_hash):
            raise HTTPException(status_code=400, detail="Senha atual incorreta")

        if new_password == current_password:
            raise HTTPException(
                status_code=400,
                detail="A nova senha deve ser diferente da atual",
            )

        hashed_password = hash_password(new_password)

    if not changes and hashed_password is None:
        raise HTTPException(status_code=400, detail="Informe ao menos um campo para atualizar")

    try:
        updated_user = update_user_profile(
            user["id"],
            hashed_password=hashed_password,
            **changes,
        )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="E-mail já cadastrado")

    if not updated_user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")

    return {
        "name": updated_user["name"],
        "email": updated_user["email"],
        "avatar_url": updated_user["avatar_url"],
    }

@router.get("/scans", response_model=ScanHistoryResponse)
def history(module: HistoryModule | None = None,
            limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
            user: dict = Depends(get_current_user)):
    return list_scan_history(module=module, user_id=user["id"], limit=limit, offset=offset)

@router.post("/avatar")
async def upload_avatar(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    contents = await file.read(MAX_SIZE_BYTES + 1)
    if len(contents) > MAX_SIZE_BYTES:
        raise HTTPException(status_code=413, detail=f"File too large. Maximum {MAX_SIZE_BYTES} bytes.")

    detected = _detect(contents)
    if detected is None:
        raise HTTPException(status_code=415, detail="Invalid format. Use JPEG, PNG, WebP, or GIF.")

    ext, _ = detected

    AVATARS_DIR.mkdir(parents=True, exist_ok=True)

    filename = f"{user['id']}_{uuid4().hex}.{ext}"
    path = AVATARS_DIR / filename

    old_url = user.get("avatar_url")
    if old_url:
        old_filename = old_url.split("/")[-1]
        if _AVATAR_FILENAME_RE.match(old_filename):
            old_path = AVATARS_DIR / old_filename
            if old_path.exists():
                old_path.unlink()

    path.write_bytes(contents)

    avatar_url = f"/storage/avatars/{filename}"
    update_avatar(user["id"], avatar_url)

    return {"avatar_url": avatar_url}
