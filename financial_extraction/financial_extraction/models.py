
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any


@dataclass
class FinancialRecord:
    company: str
    metric: str
    values: dict[str, Decimal]
    source_label: str
    page_number: int
    currency: str = "USD"
    unit: str = "millions"
    source_file: str = ""
    extraction_method: str = ""
    y_coordinate: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def value_for(self, year: str):
        return self.values.get(str(year))


@dataclass
class ValidationCheck:
    name: str
    year: str
    status: str
    calculated: Decimal | None = None
    reported: Decimal | None = None
    difference: Decimal | None = None
    reason: str | None = None


@dataclass
class ValidationReport:
    checks: list[ValidationCheck]

    @property
    def passed(self):
        return sum(c.status == "PASS" for c in self.checks)

    @property
    def failed(self):
        return sum(c.status == "FAIL" for c in self.checks)

    @property
    def missing(self):
        return sum(c.status == "MISSING" for c in self.checks)

    @property
    def total(self):
        return len(self.checks)

    @property
    def all_passed(self):
        return self.total > 0 and self.passed == self.total

    def summary(self):
        return {
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "missing": self.missing,
            "all_passed": self.all_passed,
        }


@dataclass
class ExtractionResult:
    company: str
    source_file: str
    page_number: int
    years: list[str]
    records: list[FinancialRecord]
    metadata: dict[str, Any] = field(default_factory=dict)
