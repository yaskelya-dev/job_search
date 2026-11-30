class ServiceError(Exception):
    """Базовое исключение сервисного слоя."""


class EntityNotFoundError(ServiceError):
    """Сущность не найдена."""


class EntityConflictError(ServiceError):
    """Конфликт данных / нарушение ограничений целостности."""


class InvalidEntityDataError(ServiceError):
    """Некорректные данные сущности."""
