from uuid import UUID
from fastapi.responses import FileResponse
from pathlib import Path
from uuid import uuid4
import os

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    UploadFile,
    Depends,
)
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from auth import get_current_user
from auth_models import User
from database import get_db
from evidence_models import Evidence

router = APIRouter(prefix="/evidence", tags=["Evidence"])

UPLOAD_DIR = Path(
    os.getenv(
        "UPLOAD_DIR",
        str(Path(__file__).resolve().parent.parent / "uploads")
    )
).resolve()
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 5 * 1024 * 1024

ALLOWED_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "application/pdf": ".pdf",
}

FILE_SIGNATURES = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".pdf": (b"%PDF-",),
}


@router.post("/upload")
async def upload_evidence(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        if file.content_type not in ALLOWED_TYPES:
            raise HTTPException(
                status_code=400,
                detail="Only PNG, JPG, and PDF files are allowed."
            )

        extension = ALLOWED_TYPES[file.content_type]
        contents = await file.read(MAX_FILE_SIZE + 1)

        if len(contents) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File must be 5 MB or smaller."
            )

        if not contents.startswith(FILE_SIGNATURES[extension]):
            raise HTTPException(
                status_code=400,
                detail="Invalid file format."
            )

        file_id = uuid4()
        filename = f"{file_id}{extension}"
        destination = UPLOAD_DIR / filename

        original_name = os.path.basename(
            file.filename or "evidence"
        )[:255]

        try:
            with open(destination, "xb") as output:
                output.write(contents)
        except OSError:
            raise HTTPException(
                status_code=500,
                detail="Could not save evidence."
            )

        evidence = Evidence(
            id=file_id,
            user_id=current_user.id,
            filename=filename,
            original_name=original_name,
            content_type=file.content_type,
            file_size=len(contents),
        )

        try:
            db.add(evidence)
            db.commit()
        except SQLAlchemyError:
            db.rollback()
            destination.unlink(missing_ok=True)

            raise HTTPException(
                status_code=500,
                detail="Could not register evidence."
            )

        return {
            "message": "Evidence uploaded successfully",
            "file_id": str(file_id),
            "filename": filename,
            "original_name": original_name,
        }

    finally:
        await file.close()
@router.get("/{evidence_id}")
def get_evidence(
    evidence_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    evidence = db.query(Evidence).filter(
        Evidence.id == evidence_id
    ).first()

    if not evidence:
        raise HTTPException(
            status_code=404,
            detail="Evidence not found."
        )

    if (
        evidence.user_id != current_user.id
        and current_user.role != "moderator"
    ):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access this evidence."
        )

    file_path = UPLOAD_DIR / evidence.filename

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Evidence file not found."
        )

    return FileResponse(
        path=file_path,
        media_type=evidence.content_type,
        filename=evidence.original_name,
        headers={"Cache-Control": "private, no-store"}
    )
