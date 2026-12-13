"""Erros que os executores de tarefa podem levantar. Os códigos nunca carregam conteúdo."""


class JobError(Exception):
    """Falha de uma tarefa, com um código padronizado (nunca texto livre nem dado clínico)."""

    retryable = False

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class RetryableJobError(JobError):
    """Falha temporária: a tarefa pode ser tentada de novo."""

    retryable = True


class PermanentJobError(JobError):
    """Falha definitiva: não adianta tentar de novo."""
