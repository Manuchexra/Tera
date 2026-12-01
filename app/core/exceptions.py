from fastapi import HTTPException, status


class AppError(HTTPException):
    """Barcha biznes xatolar uchun asosiy klass."""

    def __init__(self, detail: str, code: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        super().__init__(status_code=status_code, detail={"code": code, "message": detail})


class NotFoundError(AppError):
    def __init__(self, detail: str = "Topilmadi", code: str = "not_found"):
        super().__init__(detail, code, status.HTTP_404_NOT_FOUND)


class PermissionDeniedError(AppError):
    def __init__(self, detail: str = "Ruxsat yo'q", code: str = "permission_denied"):
        super().__init__(detail, code, status.HTTP_403_FORBIDDEN)


class UnauthorizedError(AppError):
    def __init__(self, detail: str = "Avtorizatsiya talab qilinadi", code: str = "unauthorized"):
        super().__init__(detail, code, status.HTTP_401_UNAUTHORIZED)


class ConflictError(AppError):
    def __init__(self, detail: str = "Ziddiyat", code: str = "conflict"):
        super().__init__(detail, code, status.HTTP_409_CONFLICT)