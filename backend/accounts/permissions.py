from rest_framework.permissions import BasePermission


PASSWORD_CHANGE_REQUIRED_MESSAGE = (
    'Devam etmek için önce geçici şifrenizi değiştirmeniz gerekmektedir.'
)


def _must_change_password(user):
    return bool(
        user
        and getattr(user, 'is_authenticated', False)
        and getattr(user, 'must_change_password', False)
    )


def _is_admin(user):
    return bool(
        user
        and user.is_authenticated
        and (
            user.is_staff
            or user.is_superuser
            or getattr(user, 'user_type', None) == 'ADMIN'
        )
    )


def _is_instructor(user):
    return bool(
        user
        and user.is_authenticated
        and getattr(user, 'user_type', None) == 'INSTRUCTOR'
    )


def _is_student(user):
    return bool(
        user
        and user.is_authenticated
        and getattr(user, 'user_type', None) == 'STUDENT'
    )


class IsPasswordChangeCompleted(BasePermission):
    message = PASSWORD_CHANGE_REQUIRED_MESSAGE

    def has_permission(self, request, view):
        return not _must_change_password(request.user)


class IsAdminRole(BasePermission):
    message = 'Bu işlem için yönetici (ADMIN) yetkisi gereklidir.'

    def has_permission(self, request, view):
        if _must_change_password(request.user):
            self.message = PASSWORD_CHANGE_REQUIRED_MESSAGE
            return False
        return _is_admin(request.user)


class IsInstructorRole(BasePermission):
    message = 'Bu işlem için eğitmen (INSTRUCTOR) yetkisi gereklidir.'

    def has_permission(self, request, view):
        if _must_change_password(request.user):
            self.message = PASSWORD_CHANGE_REQUIRED_MESSAGE
            return False
        return _is_instructor(request.user)


class IsStudentRole(BasePermission):
    message = 'Bu işlem için öğrenci (STUDENT) yetkisi gereklidir.'

    def has_permission(self, request, view):
        if _must_change_password(request.user):
            self.message = PASSWORD_CHANGE_REQUIRED_MESSAGE
            return False
        return _is_student(request.user)


class IsAdminOrInstructorRole(BasePermission):
    message = 'Bu işlem için yönetici veya eğitmen yetkisi gereklidir.'

    def has_permission(self, request, view):
        if _must_change_password(request.user):
            self.message = PASSWORD_CHANGE_REQUIRED_MESSAGE
            return False
        return _is_admin(request.user) or _is_instructor(request.user)
