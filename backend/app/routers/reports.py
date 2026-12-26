from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.database import get_conn
from app.security import get_current_user

router = APIRouter(prefix="/api/v1/reports", tags=["PDF Reports"])


@router.get("/{report_id}/download")
def download_report(report_id: str, user: dict = Depends(get_current_user)) -> FileResponse:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT r.*, a.customer_id
        FROM reports r
        JOIN assessment_results a ON a.id = r.assessment_id
        WHERE r.id = ?
        """,
        (report_id,),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Report not found.")

    if user["role"] not in ("admin", "hydrogeologist") and row["customer_id"] != user["cid"]:
        raise HTTPException(status_code=403, detail="Access denied to this report.")

    pdf_path = Path(row["pdf_file_path"])
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="PDF file missing on disk.")

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"{row['report_number']}.pdf",
    )
