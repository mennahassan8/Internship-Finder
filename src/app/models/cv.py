import os
from datetime import datetime

from werkzeug.utils import secure_filename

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

    # TODO(bonus): remove these zero-SQL compatibility shims after callers
    # and tests have migrated to CVRepository.
    @staticmethod
    def get_active(student_profile_id):
        from ..repositories.cv_repository import CVRepository

        return CVRepository().get_active(student_profile_id)

    @staticmethod
    def find_by_id(cv_id):
        from ..repositories.cv_repository import CVRepository

        return CVRepository().get_by_id(cv_id)

    @staticmethod
    def store(student_profile_id, file_name, file_bytes, upload_root):
        from ..repositories.cv_repository import CVRepository

        return CVRepository().store(student_profile_id, file_name, file_bytes, upload_root)

    @staticmethod
    def replace(student_profile_id, file_name, file_bytes, upload_root):
        from ..repositories.cv_repository import CVRepository

        return CVRepository().replace(
            student_profile_id, file_name, file_bytes, upload_root
        )

    @staticmethod
    def remove_active(student_profile_id):
        from ..repositories.cv_repository import CVRepository

        return CVRepository().remove_active(student_profile_id)

    @staticmethod
    def is_accessible_by_employer(cv_id, employer_user_id):
        from ..repositories.cv_repository import CVRepository

        return CVRepository().is_accessible_by_employer(cv_id, employer_user_id)
