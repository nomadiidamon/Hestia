import json

from Hestia.software.dependency import (
    CheckResult,
    CustomDependency,
    DependencyRegistry,
    DependencyStatus,
)
from Hestia.software.doctor import Diagnostic, DiagnosticSeverity, Doctor


def test_doctor_health_ignores_warnings_but_errors_are_unhealthy():
    registry = DependencyRegistry()
    registry.register(CustomDependency(
        "ready", lambda: CheckResult(DependencyStatus.SATISFIED, "Available")
    ))
    doctor = Doctor(registry)

    warning_report = doctor.run(diagnostics=[
        Diagnostic("notice", "Informational warning", DiagnosticSeverity.WARNING),
    ])
    error_report = doctor.run(diagnostics=[
        Diagnostic("failure", "An error", DiagnosticSeverity.ERROR),
    ])

    assert warning_report.healthy
    assert not error_report.healthy


def test_doctor_failed_dependencies_include_optional_failures_in_report_order():
    registry = DependencyRegistry()
    registry.register_many([
        CustomDependency("optional-first", lambda: CheckResult(DependencyStatus.MISSING, "Missing"), required=False),
        CustomDependency("required", lambda: CheckResult(DependencyStatus.FAILED, "Failed")),
        CustomDependency("optional-last", lambda: CheckResult(DependencyStatus.UNKNOWN, "Unknown"), required=False),
    ])

    report = Doctor(registry).run()

    assert not report.healthy
    assert report.failed_dependencies == ["optional-first", "required", "optional-last"]


def test_doctor_report_serializes_to_json_friendly_lists():
    registry = DependencyRegistry()
    registry.register(CustomDependency(
        "missing", lambda: CheckResult(DependencyStatus.MISSING, "Missing"), required=False
    ))

    data = Doctor(registry).run(diagnostics=[
        Diagnostic("notice", "Check this", DiagnosticSeverity.WARNING, "missing", "Review setup"),
    ]).to_dict()

    encoded = json.dumps(data)
    assert json.loads(encoded)["failed_dependencies"] == ["missing"]
    assert isinstance(data["diagnostics"], list)
    assert data["diagnostics"][0]["severity"] == "warning"
