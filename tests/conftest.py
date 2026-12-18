"""Release deferred Qt widgets at module boundaries during the large test suite.

Qt deferred-delete events otherwise accumulate across thousands of tests
using one QApplication, producing multi-gigabyte runner memory growth.
"""
from __future__ import annotations

import gc


def pytest_runtest_teardown(item, nextitem):
    if not item.module.__name__.startswith("test_qt_"):
        return
    try:
        from PySide6.QtCore import QCoreApplication, QEvent
        from PySide6.QtWidgets import QApplication
    except ImportError:
        return
    app = QApplication.instance()
    if app is None:
        return
    gc.collect()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
