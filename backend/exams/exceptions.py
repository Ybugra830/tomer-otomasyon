class ExamServiceError(Exception):
    """Exams servis katmanı taban hatası."""

    status_code = 400

    def __init__(self, message, *, status_code=None, extra=None):
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code
        self.extra = extra or {}

    def to_response_data(self):
        data = {'error': str(self)}
        data.update(self.extra)
        return data


class ExamPermissionError(ExamServiceError):
    status_code = 403


class ExamNotFoundError(ExamServiceError):
    status_code = 404


class ExamGoneError(ExamServiceError):
    status_code = 410
