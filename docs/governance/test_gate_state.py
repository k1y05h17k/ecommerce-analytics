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
        accepted_1b = dict(gate_1b, gate_status=foundation["1B"],
                           approved_gates=foundation, pending_approval=None)
        started_1c = dict(gate_1c, gate_status="IN_PROGRESS", pending_approval=None)
        check("REG-002", authorized_transition(accepted_1b, started_1c, activation_authorized=True)
              and not authorized_transition(gate_1b, started_1c, activation_authorized=True)
              and not authorized_transition(accepted_1b, gate_1c, activation_authorized=True))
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

        approval_2 = {
            "evidence_id": "EV-2-ACEITE-HUMANO-FINAL",
            "artifact_ref": "docs/project/decisions.md#d-006--aceite-humano-final-do-gate-2",
            "result": {"approved_by": "HUMAN", "status": "APPROVED_WITH_REMARKS"},
        }
        approved_through_2 = dict(approved, **{"2": approval_2["result"]["status"]})
        accepted_2 = dict(gate_2, gate_status=approved_through_2["2"],
                          approved_gates=approved_through_2,
                          evidence_refs=[*gate_2["evidence_refs"], approval_2["evidence_id"]])
        gate_3 = dict(accepted_2, current_gate="3", gate_status="IN_PROGRESS",
                      active_task="etl", active_agent="DE")
        activate_3 = dict(acceptance=approval_2, activation_authorized=True)
        check("REG-011", authorized_transition(accepted_2, gate_3, **activate_3))
        unqualified = dict(approved_through_2, **{"2": "APPROVED"})
        check("REG-012", authorized_transition(
            dict(accepted_2, gate_status="APPROVED", approved_gates=unqualified),
            dict(gate_3, approved_gates=unqualified),
            acceptance=dict(approval_2, result={"approved_by": "HUMAN", "status": "APPROVED"}),
            activation_authorized=True,
        ))
        check("REG-013", not authorized_transition(accepted_2, gate_3, acceptance=approval_2))
        for status in ("READY_FOR_APPROVAL", "BLOCKED", "REJECTED"):
            check(f"REG-014 ({status})", not authorized_transition(
                dict(gate_2, gate_status=status, pending_approval="2"), gate_3, **activate_3,
            ))
        missing_prerequisite = dict(approved_through_2)
        del missing_prerequisite["1C"]
        check("REG-015", not authorized_transition(
            accepted_2, dict(gate_3, approved_gates=missing_prerequisite), **activate_3,
        ))
        gate_4 = dict(gate_3, current_gate="4",
                      approved_gates=dict(approved_through_2, **{"3": "APPROVED"}))
        check("REG-016", not authorized_transition(accepted_2, gate_4, **activate_3)
              and not authorized_transition(gate_3, gate_3, **activate_3))
        check("REG-017", not authorized_transition(accepted_2, dict(
            gate_3, approved_gates=dict(approved_through_2, **{"1B": "APPROVED"}),
        ), **activate_3))
        check("REG-018", not authorized_transition(accepted_2, gate_3, activation_authorized=True)
              and not authorized_transition(accepted_2, gate_3, **activation)
              and not authorized_transition(accepted_2, dict(gate_3, evidence_refs=[]), **activate_3))

    check_state_contract(real_state)
    check_gate_1c_state()


if __name__ == "__main__":
    run()
