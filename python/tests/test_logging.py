import logging

from Hestia import logging as hestia_logging


class FakeCategory:
    def __init__(self):
        self.events = []

    def debug(self, message):
        self.events.append(("debug", message))

    def info(self, message):
        self.events.append(("info", message))

    def warning(self, message):
        self.events.append(("warning", message))

    def error(self, message):
        self.events.append(("error", message))

    def exception(self, error, message):
        self.events.append(("exception", error, message))


class FakeLivy:
    instances = []

    def __init__(self, name, *, path):
        self.name = name
        self.path = path
        self.initialized = False
        self.categories = {}
        type(self).instances.append(self)

    def initialize(self):
        self.initialized = True
        return True

    def get_last_failure(self):
        return None

    def create_category(self, name):
        return self.categories.setdefault(name, FakeCategory())

    def shutdown(self):
        self.initialized = False


def test_configure_and_shutdown_logging_round_trip(monkeypatch, tmp_path):
    logger = logging.getLogger("Hestia")
    original_level = logger.level
    original_handlers = list(logger.handlers)
    FakeLivy.instances = []
    monkeypatch.setattr(hestia_logging, "Livy", FakeLivy)

    try:
        logger.setLevel(logging.WARNING)
        livy = hestia_logging.configure_logging(tmp_path / "hestia.log", level=logging.DEBUG)
        assert logger.level == logging.DEBUG
        assert livy.initialized

        logger.info("logging route works")
        category = livy.categories["Hestia"]
        assert category.events == [("info", "logging route works")]

        hestia_logging.shutdown_logging()
        assert not livy.initialized
        assert logger.level == logging.WARNING
        assert not any(isinstance(handler, hestia_logging._LivyHandler) for handler in logger.handlers)
    finally:
        hestia_logging.shutdown_logging()
        logger.handlers[:] = original_handlers
        logger.setLevel(original_level)


def test_reconfigure_logging_replaces_route_and_restores_original_level(monkeypatch, tmp_path):
    logger = logging.getLogger("Hestia")
    original_level = logger.level
    original_handlers = list(logger.handlers)
    FakeLivy.instances = []
    monkeypatch.setattr(hestia_logging, "Livy", FakeLivy)

    try:
        logger.setLevel(logging.ERROR)
        first = hestia_logging.configure_logging(tmp_path / "first.log", level=logging.INFO)
        second = hestia_logging.configure_logging(tmp_path / "second.log", level=logging.DEBUG)

        assert first is not second
        assert not first.initialized
        assert second.initialized
        assert logger.level == logging.DEBUG

        hestia_logging.shutdown_logging()
        assert not second.initialized
        assert logger.level == logging.ERROR
    finally:
        hestia_logging.shutdown_logging()
        logger.handlers[:] = original_handlers
        logger.setLevel(original_level)
