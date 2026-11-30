"""Regressões focadas na preservação histórica de 1B e nas transições."""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from validate import (
    ROOT, RUNTIME, authorized_transition, check, check_gate_1c_state,
    check_state_contract, gate_1b_state_checks, historical_gate_1b_valid,
    operational_state_valid, run_independent_checks,
)


def run():
    backlog = (ROOT / "docs/project/backlog.md").read_text()
    handoff = json.loads((RUNTIME / "handoffs/T-1B.yaml").read_text())
    tasks = json.loads((RUNTIME.parent / "workflows/dag.yaml").read_text())["tasks"]
    evidence = set(handoff["evidence_refs"])
    real_state = json.loads((RUNTIME / "state.yaml").read_text())

    with TemporaryDirectory() as directory:
        fixture = Path(directory) / "state.yaml"

        def state(**changes):
            fixture.write_text(json.dumps(dict(real_state, **changes)))
            return json.loads(fixture.read_text())

        approvals = {"0": "APPROVED", "1A": "APPROVED_WITH_REMARKS"}
        gate_1b = state(
            current_gate="1B", pending_approval="1B", gate_status="READY_FOR_APPROVAL",
            active_task="docs/project/backlog.md#t-1b--agentes-contratos-e-paralelismo",
            active_agent="ORCH", approved_gates=approvals, evidence_refs=list(evidence),
        )
        foundation = dict(approvals, **{"1B": "APPROVED_WITH_REMARKS"})
        gate_1c = state(current_gate="1C", pending_approval="1C",
                        gate_status="READY_FOR_APPROVAL", approved_gates=foundation)
        approved = dict(foundation, **{"1C": "APPROVED_WITH_REMARKS"})
        acceptance = {
            "evidence_id": "EV-1C-ACEITE-HUMANO-FINAL",
            "artifact_ref": "docs/project/decisions.md#d-005--aceite-humano-final-do-gate-1c",
            "result": {"approved_by": "HUMAN", "status": approved["1C"]},
        }
        accepted_1c = dict(gate_1c, gate_status=approved["1C"], approved_gates=approved,
                           pending_approval=None, evidence_refs=[acceptance["evidence_id"]])
        gate_2 = state(current_gate="2", pending_approval=None, gate_status="IN_PROGRESS",
                       active_task="T-2", active_agent="OPS",
                       approved_gates=approved, evidence_refs=accepted_1c["evidence_refs"])
        activation = dict(acceptance=acceptance, activation_authorized=True)
        missing_1b = dict(gate_1c, approved_gates=approvals)
        skipped = dict(gate_2, approved_gates=foundation)
        check("REG-001", operational_state_valid(gate_1b)
              and historical_gate_1b_valid(gate_1b, backlog, handoff, tasks, evidence))
        check("REG-002", authorized_transition(gate_1b, gate_1c))
        check("REG-003", authorized_transition(accepted_1c, gate_2, **activation))
        check("REG-004", not operational_state_valid(missing_1b)
              and not authorized_transition(gate_1b, missing_1b))
        check("REG-005", not operational_state_valid(skipped)
              and not authorized_transition(gate_1b, gate_2))
        check("REG-006", not operational_state_valid(dict(gate_1c, pending_approval="1B"))
              and not authorized_transition(dict(gate_1c, gate_status="BLOCKED"), gate_2))
        check("REG-007", historical_gate_1b_valid(gate_2, backlog, handoff, tasks, evidence)
              and not historical_gate_1b_valid(gate_2, backlog, handoff, tasks, set()))

        policy = Path(directory) / "policy.md"
        policy.write_text("Política de teste")
        output = io.StringIO()
        with redirect_stdout(output):
            failures = run_independent_checks(gate_1b_state_checks(
                missing_1b, backlog, handoff, tasks, evidence, {policy}, {policy},
            ))
        check("REG-008", failures == ["T21"] and "T21: FAIL" in output.getvalue()
              and "T22: PASS" in output.getvalue())
        check("REG-009", not authorized_transition(gate_1c, gate_2, **activation)
              and not authorized_transition(accepted_1c, gate_2, activation_authorized=True)
              and not authorized_transition(accepted_1c, gate_2, acceptance=acceptance)
              and not authorized_transition(accepted_1c, gate_2, activation_authorized=True,
                                            acceptance=dict(acceptance, result={"approved_by": "QA"})))
        check("REG-010", not authorized_transition(accepted_1c, skipped, **activation)
              and not authorized_transition(gate_2, gate_2, **activation)
              and not authorized_transition(accepted_1c, dict(gate_2, evidence_refs=[]), **activation)
              and not authorized_transition(accepted_1c, dict(gate_2, approved_gates={
                  **approved, "1C": "APPROVED",
              }), **activation))

    check_state_contract(real_state)
    check_gate_1c_state()


if __name__ == "__main__":
    run()
