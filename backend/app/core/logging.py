"""Evita registrar requisições, respostas e URLs das integrações."""

import logging


class ProviderLogRecordFactory:
    def __init__(self, factory):
        self.factory = factory

    def __call__(self, *args, **kwargs) -> logging.LogRecord:
        record = self.factory(*args, **kwargs)
        if record.name.split(".", 1)[0] in {"openai", "httpx", "httpcore"}:
            record.msg = "Evento de integração. Detalhes omitidos por privacidade."
            record.args = ()
            record.exc_info = None
            record.exc_text = None
            record.stack_info = None
        return record


def configure_provider_logging() -> None:
    factory = logging.getLogRecordFactory()
    if not isinstance(factory, ProviderLogRecordFactory):
        logging.setLogRecordFactory(ProviderLogRecordFactory(factory))
