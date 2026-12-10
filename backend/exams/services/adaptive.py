from .exceptions import ExamGoneError


def adaptive_exam_start(*, student):
    """Kapsam dışı eski adaptif sınav başlatma akışı kalıcı olarak devre dışı bırakılmıştır."""
    raise ExamGoneError(
        'Adaptif sınav akışı kapsam dışıdır ve devre dışı bırakılmıştır. '
        'Lütfen size atanan statik sınavı çözünüz.'
    )


def adaptive_answer_submit(*, student, session_id, question_id, selected_option):
    """Kapsam dışı eski adaptif sınav cevap gönderimi kalıcı olarak devre dışı bırakılmıştır."""
    raise ExamGoneError(
        'Adaptif sınav cevap gönderimi kapsam dışıdır ve devre dışı bırakılmıştır.'
    )


def adaptive_exam_result_get(*, student, session_id):
    """Kapsam dışı eski adaptif sınav sonuç ucu kalıcı olarak devre dışı bırakılmıştır."""
    raise ExamGoneError(
        'Adaptif sınav sonuç ucu kapsam dışıdır ve devre dışı bırakılmıştır.'
    )
