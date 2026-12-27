"""TrainAIR deterministic engine foundation (synthetic test scope).

The unvalidated core is exported as ``generate_plan_core``. Application callers
must use ``trainair_contracts.generate_plan`` / ``ValidatedEngine`` so JSON
Schema validation cannot be bypassed.
"""

from .canonical import deterministic_id
from .engine import generate_plan as generate_plan_core

__all__ = ["deterministic_id", "generate_plan_core"]
