import os
from datetime import datetime

from werkzeug.utils import secure_filename

from ..db import get_db

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB (5,242,880 bytes)
ALLOWED_MIME_TYPES = {
    "",
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",
}
PDF_MAGIC = b"%PDF-"


def _safe_display_name(raw_name):
    cleaned = secure_filename(raw_name or "")
    if not cleaned:
        cleaned = "cv.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    if len(cleaned) > 255:
        stem, ext = os.path.splitext(cleaned)
        cleaned = f"{stem[:255 - len(ext)]}{ext}"
    return cleaned


class CV:
    def __init__(self, cv_id, student_profile_id, file_name, file_type,
                 file_size_bytes, storage_reference, is_active=True,
                 uploaded_at=None):
        self.cv_id = cv_id
        self.student_profile_id = student_profile_id
        self.file_name = file_name
        self.file_type = file_type
        self.file_size_bytes = file_size_bytes
        self.storage_reference = storage_reference
        self.is_active = bool(is_active)
        self.uploaded_at = uploaded_at

    def size_display(self):
        size = self.file_size_bytes or 0
        if size >= 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} MB"
        if size >= 1024:
            return f"{max(1, round(size / 1024))} KB"
        return f"{size} B"

    def uploaded_display(self):
        if not self.uploaded_at:
            return "Just now"
        if isinstance(self.uploaded_at, datetime):
            return self.uploaded_at.strftime("%d %b %Y")
        return str(self.uploaded_at)

    def resolve_disk_path(self, upload_root):
        if not self.storage_reference:
            return None
        root_abs = os.path.abspath(upload_root)
        target_abs = os.path.abspath(os.path.join(root_abs, self.storage_reference))
        try:
            if os.path.commonpath([root_abs, target_abs]) != root_abs:
                return None
        except ValueError:
            return None
        return target_abs

    @staticmethod
    def validate(file_storage, max_bytes=MAX_FILE_SIZE_BYTES):
        """Validate uploaded CV file (PDF only, > 0 and <= 5 MB).

        Returns (is_valid, error_message, file_bytes, safe_filename).
        """
        if file_storage is None or not (file_storage.filename or "").strip():
            return False, "Please choose a PDF file to upload.", None, None

        raw_name = file_storage.filename.strip()
        if not raw_name.lower().endswith(".pdf"):
            return False, "Only PDF files (.pdf) are accepted.", None, None

        mimetype = (getattr(file_storage, "mimetype", None) or "").lower().strip()
        if mimetype not in ALLOWED_MIME_TYPES:
            return False, "Only PDF files (.pdf) are accepted.", None, None

        stream = file_storage.stream
        try:
            stream.seek(0)
        except Exception:
            pass

        data = stream.read(max_bytes + 1)
        try:
            stream.seek(0)
        except Exception:
            pass

        if not data:
            return False, "The selected PDF file is empty.", None, None

        if len(data) > max_bytes:
            return False, "CV file must be 5 MB or smaller.", None, None

        if not data.startswith(PDF_MAGIC):
            return False, "The uploaded file is not a valid PDF document.", None, None

        return True, None, data, _safe_display_name(raw_name)

    @staticmethod
    def get_active(student_profile_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT * FROM cvs "
                "WHERE student_profile_id = %s AND is_active = TRUE "
                "ORDER BY uploaded_at DESC, cv_id DESC LIMIT 1",
                (student_profile_id,),
            )
            row = cur.fetchone()
        return CV(**row) if row else None

    @staticmethod
    def find_by_id(cv_id):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT * FROM cvs WHERE cv_id = %s", (cv_id,))
            row = cur.fetchone()
        return CV(**row) if row else None

    @staticmethod
    def store(student_profile_id, file_name, file_bytes, upload_root):
        """Store PDF on disk outside static/ and insert active CV metadata."""
        db = get_db()
        written_path = None
        try:
            with db.cursor() as cur:
                cur.execute(
                    "UPDATE cvs SET is_active = FALSE "
                    "WHERE student_profile_id = %s AND is_active = TRUE",
                    (student_profile_id,),
                )
                cur.execute(
                    "INSERT INTO cvs (student_profile_id, file_name, file_type, "
                    "file_size_bytes, storage_reference, is_active) "
                    "VALUES (%s, %s, 'pdf', %s, '', TRUE)",
                    (student_profile_id, file_name, len(file_bytes)),
                )
                cv_id = cur.lastrowid
                rel_ref = f"cv/{student_profile_id}/{cv_id}.pdf"
                cur.execute(
                    "UPDATE cvs SET storage_reference = %s WHERE cv_id = %s",
                    (rel_ref, cv_id),
                )

            target_dir = os.path.join(os.path.abspath(upload_root), "cv", str(student_profile_id))
            os.makedirs(target_dir, exist_ok=True)
            written_path = os.path.join(target_dir, f"{cv_id}.pdf")
            with open(written_path, "wb") as fh:
                fh.write(file_bytes)

            db.commit()
        except Exception:
            db.rollback()
            if written_path and os.path.exists(written_path):
                try:
                    os.remove(written_path)
                except OSError:
                    pass
            raise

        return CV.find_by_id(cv_id)

    @staticmethod
    def replace(student_profile_id, file_name, file_bytes, upload_root):
        """Replace the active CV while keeping earlier rows for past applications."""
        return CV.store(student_profile_id, file_name, file_bytes, upload_root)

    @staticmethod
    def remove_active(student_profile_id):
        """Deactivate the student's active CV without breaking submitted applications."""
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "UPDATE cvs SET is_active = FALSE "
                "WHERE student_profile_id = %s AND is_active = TRUE",
                (student_profile_id,),
            )
            affected = cur.rowcount
        db.commit()
        return affected > 0

    @staticmethod
    def is_accessible_by_employer(cv_id, employer_user_id):
        """True only if the employer owns an opportunity with an application using cv_id."""
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM applications a "
                "JOIN opportunities o ON o.opportunity_id = a.opportunity_id "
                "JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id "
                "WHERE a.cv_id = %s AND ep.user_id = %s LIMIT 1",
                (cv_id, employer_user_id),
            )
            return cur.fetchone() is not None
