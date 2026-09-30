"""DICOM UID validation (PS3.5 §9.1 — Value Representation UI).

A conformant UID is 1..64 chars of digits and dots, made of components that are
either "0" or have no leading zero. Identity comparisons are always exact string
comparisons — a UID is NEVER normalized or "fixed" here.

Leading-zero components (e.g. "…498.0000000001", common in real equipment and in
the Gateway contract example) are non-conformant but unambiguous: reported as
`NON_CONFORMANT` (a warning), not as invalid.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

MAX_UID_LENGTH = 64
_CHARS = re.compile(r"^[0-9.]+$")


class UidProblem(StrEnum):
    MISSING = "missing"
    TOO_LONG = "too_long"
    INVALID_CHARACTERS = "invalid_characters"
    EMPTY_COMPONENT = "empty_component"
    NON_CONFORMANT = "leading_zero_component"


@dataclass(frozen=True, slots=True)
class UidCheck:
    problem: UidProblem | None

    @property
    def is_usable(self) -> bool:
        """Usable as an identity (possibly non-conformant)."""
        return self.problem in (None, UidProblem.NON_CONFORMANT)

    @property
    def is_conformant(self) -> bool:
        return self.problem is None


def check_uid(value: str | None) -> UidCheck:
    if value is None or value == "":
        return UidCheck(UidProblem.MISSING)
    if len(value) > MAX_UID_LENGTH:
        return UidCheck(UidProblem.TOO_LONG)
    if not _CHARS.match(value):
        return UidCheck(UidProblem.INVALID_CHARACTERS)
    components = value.split(".")
    if any(c == "" for c in components):
        return UidCheck(UidProblem.EMPTY_COMPONENT)
    if any(len(c) > 1 and c.startswith("0") for c in components):
        return UidCheck(UidProblem.NON_CONFORMANT)
    return UidCheck(None)
