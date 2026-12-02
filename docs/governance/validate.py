"""Verifica a governança local com a biblioteca padrão."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "docs/governance/runtime"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(root, paths):
    entries = [(path, digest(root / path)) for path in sorted(paths)]
    return hashlib.sha256(json.dumps(entries).encode()).hexdigest()


def context_valid(root, index, path):
    entry = index[path]
    return (
        entry["status"] == "VALID"
        and (root / path).is_file()
        and entry["fingerprint"] == digest(root / path)
        and all(context_valid(root, index, dep) for dep in entry["dependencies"])
    )


def evidence_status(root, entry, environment, *, rerun_required=False):
    status = entry["status"]
    if status != "VALID":
        return status
    fresh = (
        not rerun_required
        and entry["environment"] == environment
        and all((root / path).is_file() for path in entry["dependencies"])
        and entry["input_fingerprint"] == fingerprint(root, entry["dependencies"])
    )
    return "VALID" if fresh else "STALE"


def check(test, condition):
    if not condition:
        raise AssertionError(test)
    print(f"{test}: PASS")


def check_state_contract(state):
    check("T01", state.keys() == {
        "schema_version", "project", "current_gate", "gate_status", "active_task",
        "active_agent", "approved_gates", "pending_approval", "blockers",
        "decision_refs", "evidence_refs", "next_action",
    } | ({"review_contract_ref"} if "review_contract_ref" in state else set())
      and ("review_contract_ref" not in state
           or state["review_contract_ref"] == "docs/governance/contracts/foundation-review.yaml")
      and state["approved_gates"].get("0") == "APPROVED"
      and operational_state_valid(state))


def main(*, layout_only=False):
    state = json.loads((RUNTIME / "state.yaml").read_text())
    check_state_contract(state)

    entries = json.loads((RUNTIME / "context-index.yaml").read_text())["entries"]
    index = {entry["path"]: entry for entry in entries}
    check("T02", bool(index) and all(context_valid(ROOT, index, path) for path in index))

    if not layout_only:
        check_fixtures()

    task_path, task_anchor = state["active_task"].split("#")
    backlog = (ROOT / task_path).read_text()
    headings = re.findall(r"^## (.+)$", backlog, re.M)
    anchors = [re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings]
    check("T07", task_anchor in anchors and bool(state["active_agent"])
          and bool(state["next_action"]) and operational_state_valid(state))

    if not layout_only:
        check_requirements_and_gates(backlog)
    check_layout(state, index)


def check_requirements_and_gates(backlog):
    requirements = (ROOT / "docs/project/requirements.md").read_text()
    check("T09", re.findall(r"^\| (ACA-\d{3}) \|", requirements, re.M)
          == [f"ACA-{number:03}" for number in range(1, 10)])
    approved_sequence = ["0", "1A", "1B", "1C", "2", "3", "4", "5A", "5B", "6", "7", "8"]
    check("T10", re.findall(r"^\| (\d+[A-Z]?) —", backlog, re.M) == approved_sequence)



def check_layout(state, index):
    documents = [ROOT / name for name in ("AGENTS.md", "CLAUDE.md")]
    documents.extend((ROOT / "docs").rglob("*.md"))
    for document in documents:
        content = document.read_text()
        for target in re.findall(r"\]\(([^)]+)\)", content):
            if "://" not in target:
                path, _, _ = target.partition("#")
                check_target = document.parent / path
                if path and not check_target.is_file():
                    raise AssertionError(f"{document}: referência inválida {target}")
        if re.search(r"\.agents/(?:policies|runtime)", content):
            raise AssertionError(f"{document}: referência ao layout anterior")

    for reference in state["decision_refs"] + [item["summary_ref"] for item in index.values()]:
        path, _, anchor = reference.partition("#")
        content = (ROOT / path).read_text()
        if anchor:
            if path == "docs/governance/runtime/evidence-index.yaml":
                anchors = [entry["evidence_id"].lower() for entry in json.loads(content)["entries"]]
            else:
                headings = re.findall(r"^#{1,6} (.+)$", content, re.M)
                anchors = [re.sub(r"[^\w -]", "", text.lower()).replace(" ", "-") for text in headings]
            if anchor not in anchors:
                raise AssertionError(reference)

    policy_names = {"global.md", "context-management.md", "token-budget.md"}
    copies = [path for path in documents if path.name in policy_names]
    check("LAYOUT_REFERENCES", set(copies) == {
        RUNTIME.parent / "policies" / name for name in policy_names
    })
    reserved = ("registry.yaml", "definitions", "contracts", "workflows", "runtime/handoffs")
    if state["current_gate"] == "1A":
        check("LAYOUT_GATE_1B", all(not (RUNTIME.parent / item).exists() for item in reserved))

    standard = (ROOT / "docs/engineering-standards/ENG-TOKEN.md").read_text()
    rows = re.findall(r"^\| (ENG-TOKEN-\d{3}) \|(.+)\|$", standard, re.M)
    check("ENG_TOKEN_CATALOG", [rule for rule, _ in rows]
          == [f"ENG-TOKEN-{number:03}" for number in range(1, 17)]
          and all(len(fields.split("|")) == 5 and all(part.strip() for part in fields.split("|"))
                  for _, fields in rows))


def check_fixtures():
    with TemporaryDirectory() as directory:
        fixture = Path(directory)
        for name in ("source", "dependency", "leaf"):
            (fixture / name).write_text(name)
        chain = {
            "source": ["dependency"], "dependency": ["leaf"], "leaf": [],
        }
        fixture_index = {
            path: {
                "status": "VALID", "fingerprint": digest(fixture / path),
                "dependencies": dependencies,
            }
            for path, dependencies in chain.items()
        }
        (fixture / "source").write_text("changed")
        check("T03", not context_valid(fixture, fixture_index, "source"))
        (fixture / "source").write_text("source")
        (fixture / "leaf").write_text("changed dependency")
        check("T04", not context_valid(fixture, fixture_index, "source"))

        evidence = {
            "status": "VALID", "environment": "fixture", "dependencies": ["source", "leaf"],
            "input_fingerprint": fingerprint(fixture, ["source", "leaf"]),
        }
        check("T05", evidence_status(fixture, evidence, "fixture") == "VALID")
        (fixture / "leaf").write_text("changed after execution")
        changed_input = evidence_status(fixture, evidence, "fixture")
        (fixture / "leaf").write_text("changed dependency")
        check("T06", changed_input == "STALE"
              and evidence_status(fixture, evidence, "other") == "STALE"
              and evidence_status(fixture, evidence, "fixture", rerun_required=True) == "STALE")

def activation_level(*, specialized=False, critical=False):
    if critical:
        return "C"
    return "B" if specialized else "A"


def parallel_allowed(left, right, *, authorized, beneficial, isolated):
    if not (authorized and beneficial and left["ready"] and right["ready"]):
        return False
    left_writes, right_writes = set(left["writes"]), set(right["writes"])
    if not (left_writes or right_writes):
        return left["independent"] and right["independent"]
    return (
        isolated and left["independent"] and right["independent"]
        and left["owner"] and right["owner"]
        and not left_writes.intersection(right_writes | set(right["reads"]))
        and not right_writes.intersection(left["reads"])
    )


def topological_order(tasks):
    from graphlib import TopologicalSorter

    for name, task in tasks.items():
        if set(task["dependencies"]) - tasks.keys():
            raise ValueError(f"{name}: dependência desconhecida")
    return tuple(TopologicalSorter({
        name: task["dependencies"] for name, task in tasks.items()
    }).static_order())


def validate_handoff(record, contract, roles):
    if record.keys() != contract["types"].keys():
        return False
    validators = {
        "text": lambda value: isinstance(value, str) and bool(value.strip()),
        "role": lambda value: isinstance(value, str) and value in roles,
        "status": lambda value: value in contract["statuses"],
        "list": lambda value: isinstance(value, list) and all(
            isinstance(item, str) and item.strip() for item in value
        ),
    }
    return all(validators[kind](record[name]) for name, kind in contract["types"].items())


def check_gate_1b():
    governance = RUNTIME.parent

    def read(path):
        return json.loads((governance / path).read_text())

    registry = read("registry.yaml")
    roles = registry["roles"]
    expected_roles = {"ORCH", "BA", "ARCH", "DE", "DA", "VIZ", "DEV", "OPS", "QA"}
    definitions = [read(path) for path in roles.values()]
    required = {
        "id", "objective", "responsibilities", "activation_conditions", "inputs",
        "outputs", "applicable_rules", "permissions", "file_ownership",
        "completion_criteria", "escalation_conditions",
    }
    check("T11", set(roles) == expected_roles
          and all(role == definition["id"] and required <= definition.keys()
                  and all(definition[field] for field in required)
                  for role, definition in zip(roles, definitions)))
    identifiers = [definition["id"] for definition in definitions]
    check("T12", len(identifiers) == len(set(identifiers)) == len(set(roles.values())))
    categories = [category for definition in definitions for category in definition["file_ownership"]]
    check("T13", len(categories) == len(set(categories)))
    policies = registry["policies"]
    check("T14", all((governance / path).is_file() for path in policies.values())
          and all(set(definition["applicable_rules"]) <= policies.keys() for definition in definitions))

    handoff = read("runtime/handoffs/T-1B.yaml")
    contract = read("contracts/handoff.yaml")
    check("T15", contract["budget_policy"] in policies
          and validate_handoff(handoff, contract, roles)
          and not validate_handoff(dict(handoff, source="UNKNOWN"), contract, roles)
          and not validate_handoff(dict(handoff, changed_files="path"), contract, roles)
          and all((ROOT / ref).is_file() for ref in handoff["output_refs"] + handoff["changed_files"]))

    tasks = read("workflows/dag.yaml")["tasks"]
    order = topological_order(tasks)
    check("T16", len(order) == len(tasks)
          and all(task["role"] in roles and all(order.index(dep) < order.index(name)
                  for dep in task["dependencies"]) for name, task in tasks.items()))
    check("T17", activation_level() == "A" and activation_level(specialized=True) == "B"
          and activation_level(specialized=True, critical=True) == "C")

    review = {"ready": True, "writes": [], "reads": ["snapshot"],
              "independent": True, "owner": "QA"}
    other = dict(review, owner="ARCH")
    options = {"authorized": True, "beneficial": True, "isolated": False}
    check("T18", parallel_allowed(review, other, **options)
          and not parallel_allowed(review, dict(other, ready=False), **options))
    edit = dict(review, writes=["shared"])
    overlap = dict(other, writes=["shared"])
    check("T19", not parallel_allowed(edit, overlap, **dict(options, isolated=True))
          and not parallel_allowed(edit, dict(other, writes=["different"]), **options))

    codex = (ROOT / "AGENTS.md").read_text()
    claude = (ROOT / "CLAUDE.md").read_text()
    check("T20", "docs/governance/runtime/state.yaml" in codex
          and "docs/governance/policies/context-management.md" in codex
          and "(AGENTS.md)" in claude
          and all((ROOT / path).is_file() for path in (
              "docs/governance/runtime/state.yaml", "docs/governance/policies/context-management.md"
          )))

    check_gate_1b_state()


GATE_SEQUENCE = ("0", "1A", "1B", "1C", "2", "3", "4", "5A", "5B", "6", "7", "8")
APPROVALS = {"APPROVED", "APPROVED_WITH_REMARKS"}


def operational_state_valid(state):
    gate = state["current_gate"]
    status = state["gate_status"]
    if gate not in GATE_SEQUENCE or status not in {"IN_PROGRESS", "READY_FOR_APPROVAL", "BLOCKED"} | APPROVALS:
        return False
    prior = GATE_SEQUENCE[:GATE_SEQUENCE.index(gate)]
    approvals = state["approved_gates"]
    approved = status in APPROVALS
    expected = (*prior, gate) if approved else prior
    return (
        isinstance(approvals, dict)
        and set(approvals) == set(expected)
        and all(value in APPROVALS for value in approvals.values())
        and (not approved or approvals[gate] == status)
        and state["pending_approval"] == (None if approved or status == "IN_PROGRESS" else gate)
        and all(isinstance(state[field], str) and state[field].strip()
                for field in ("active_task", "active_agent", "next_action"))
    )


HUMAN_ACCEPTANCE_REFS = {
    "1C": (
        "EV-1C-ACEITE-HUMANO-FINAL",
        "docs/project/decisions.md#d-005--aceite-humano-final-do-gate-1c",
    ),
    "2": (
        "EV-2-ACEITE-HUMANO-FINAL",
        "docs/project/decisions.md#d-006--aceite-humano-final-do-gate-2",
    ),
}


def human_acceptance_valid(gate, state, evidence):
    ref, artifact = HUMAN_ACCEPTANCE_REFS[gate]
    result = evidence.get("result", {})
    return (
        evidence.get("evidence_id") == ref and ref in state["evidence_refs"]
        and evidence.get("artifact_ref") == artifact
        and result.get("approved_by") == "HUMAN"
        and result.get("status") == state["approved_gates"].get(gate)
        and result.get("status") in APPROVALS
    )


def gate_1c_human_acceptance(state, evidence):
    return human_acceptance_valid("1C", state, evidence)


def authorized_transition(previous, current, *, acceptance=None, activation_authorized=False):
    if not (operational_state_valid(previous) and operational_state_valid(current)):
        return False
    source = previous["current_gate"]
    preserves_history = (
        GATE_SEQUENCE.index(current["current_gate"]) == GATE_SEQUENCE.index(source) + 1
        and all(current["approved_gates"].get(gate) == approval
                for gate, approval in previous["approved_gates"].items())
    )
    if not (
        preserves_history
        and previous["gate_status"] in APPROVALS
        and previous["approved_gates"].get("0") == "APPROVED"
        and current["gate_status"] == "IN_PROGRESS"
        and activation_authorized is True
    ):
        return False
    if source not in HUMAN_ACCEPTANCE_REFS:
        return True
    return (
        acceptance is not None
        and human_acceptance_valid(source, previous, acceptance)
        and human_acceptance_valid(source, current, acceptance)
    )


def historical_gate_1b_valid(state, backlog, handoff, tasks, evidence):
    task_anchor = "t-1b--agentes-contratos-e-paralelismo"
    historical_task = f"docs/project/backlog.md#{task_anchor}"
    gate = state["current_gate"]
    current_1b = (
        gate == "1B" and state["active_task"] == historical_task
        and state["active_agent"] == "ORCH"
        and state["evidence_refs"] == handoff["evidence_refs"]
    )
    recorded_1b = (
        state["approved_gates"].get("1B") in APPROVALS
        and all(ref in evidence for ref in handoff["evidence_refs"])
    )
    return (
        (current_1b or recorded_1b)
        and handoff["gate"] == "1B" and handoff["task_id"] == "T-1B"
        and bool(handoff["evidence_refs"])
        and "## T-1B — Agentes, contratos e paralelismo" in backlog
        and tuple(re.findall(r"^\| (\d+[A-Z]?) —", backlog, re.M)) == GATE_SEQUENCE
        and all(task["gate"] in GATE_SEQUENCE and all(
            GATE_SEQUENCE.index(tasks[dep]["gate"]) <= GATE_SEQUENCE.index(task["gate"])
            for dep in task["dependencies"]
        ) for task in tasks.values())
    )


def run_independent_checks(checks):
    failures = []
    for name, verification in checks:
        try:
            check(name, verification())
        except (AssertionError, OSError, ValueError, KeyError, TypeError) as error:
            print(f"{name}: FAIL ({error})")
            failures.append(name)
    return failures


def gate_1b_state_checks(state, backlog, handoff, tasks, evidence, policy_paths, registered_paths):
    return (
        ("T21", lambda: operational_state_valid(state)
         and historical_gate_1b_valid(state, backlog, handoff, tasks, evidence)),
        ("T22", lambda: policy_paths == registered_paths
         and len({digest(path) for path in policy_paths}) == len(policy_paths)),
    )


def check_gate_1b_state():
    governance = RUNTIME.parent
    state = json.loads((RUNTIME / "state.yaml").read_text())
    backlog = (ROOT / "docs/project/backlog.md").read_text()
    handoff = json.loads((RUNTIME / "handoffs/T-1B.yaml").read_text())
    tasks = json.loads((governance / "workflows/dag.yaml").read_text())["tasks"]
    evidence = {
        entry["evidence_id"]
        for entry in json.loads((RUNTIME / "evidence-index.yaml").read_text())["entries"]
    }
    policies = json.loads((governance / "registry.yaml").read_text())["policies"]
    policy_paths = {path.resolve() for path in (governance / "policies").glob("*.md")}
    registered_paths = {(governance / path).resolve()
                        for key, path in policies.items() if key.startswith("POL-")}
    failures = run_independent_checks(gate_1b_state_checks(
        state, backlog, handoff, tasks, evidence, policy_paths, registered_paths,
    ))
    if failures:
        raise SystemExit(1)


def check_gate_1c():
    catalog_path = ROOT / "docs/engineering-standards/ENG-catalog.yaml"
    catalog = json.loads(catalog_path.read_text())
    rules = catalog["rules"]
    token_path = catalog_path.parent / catalog["token_catalog"]
    token_text = token_path.read_text()
    prefixes = set("ARCH CODE DESIGN DATA STAT MET VIZ UX STORY TEST SEC DEVOPS OBS PERF DOC AGENT ACA".split())
    ids = [rule["id"] for rule in rules]
    token_ids = re.findall(r"^\| (ENG-TOKEN-\d{3}) \|", token_text, re.M)
    check("T23", all(re.fullmatch(r"ENG-[A-Z]+-[0-9]{3}", identifier) for identifier in ids)
          and {identifier.split("-")[1] for identifier in ids} == prefixes
          and token_ids == [f"ENG-TOKEN-{number:03}" for number in range(1, 17)])
    obligations = [" ".join(rule["obligation"].casefold().split()) for rule in rules]
    check("T24", len(ids + token_ids) == len(set(ids + token_ids))
          and len(obligations) == len(set(obligations)))

    fields = ("obligation", "acceptance_criteria", "validation_method", "expected_evidence")
    check("T25", all(all(isinstance(rule[key], str) and rule[key].strip() for key in fields)
          and rule["severity"] in {"BLOCKER", "HIGH", "MEDIUM", "LOW"}
          and rule["kind"] in {"MANDATORY", "RECOMMENDATION"} for rule in rules))
    registry = json.loads((RUNTIME.parent / "registry.yaml").read_text())
    roles = registry["roles"]
    check("T26", all(rule["applicability"]["responsible"] in roles
          and rule["applicability"]["validator"] in roles
          and rule["applicability"]["responsible"] != rule["applicability"]["validator"]
          for rule in rules))
    backlog_path = ROOT / "docs/project/backlog.md"
    backlog = backlog_path.read_text()
    gates = re.findall(r"^\| (\d+[A-Z]?) —", backlog, re.M)
    check("T27", gates == ["0", "1A", "1B", "1C", "2", "3", "4", "5A", "5B", "6", "7", "8"]
          and all(rule["applicability"]["gates"]
                  and set(rule["applicability"]["gates"]) <= set(gates) for rule in rules))

    overview_path = ROOT / "docs/architecture/overview.md"
    overview = overview_path.read_text()
    modules = {
        name: {"dependencies": [] if deps == "—" else deps.split(", ")}
        for name, deps in re.findall(r"^\| ([a-z]+) \| ([a-z, —]+) \|", overview, re.M)
    }
    check("T28", set(modules) == {
        "ingestion", "validation", "transformation", "analytics", "metrics",
        "visualization", "app", "notebooks", "tests",
    } and len(topological_order(modules)) == len(modules)
      and all("app" not in modules[name]["dependencies"] for name in modules if name != "tests")
      and modules["visualization"]["dependencies"] == [])
    check("T29", any("grãos pedido e item de pedido" in rule["obligation"]
                     and rule["severity"] == "BLOCKER" for rule in rules))

    requirements_path = ROOT / "docs/project/requirements.md"
    requirements = requirements_path.read_text()
    check("T30", digest(requirements_path) == "b3da790509f815829a24f912333c4c1ac5cecf804ddd65854dc3506b14c673b0"
          and re.findall(r"^\| (ACA-\d{3}) \|", requirements, re.M)
          == [f"ACA-{number:03}" for number in range(1, 10)])
    check("T31", re.findall(r"^\| (VIZ-\d{3}) \|", requirements, re.M)
          == [f"VIZ-{number:03}" for number in range(1, 7)])
    check("T33", digest(token_path) == "5d80b4ee0ad88a976ccfb6b35772f1ce2c406bdab4a3f8783a561284616453d9"
          and registry["policies"]["ENG-TOKEN"] == "../engineering-standards/ENG-TOKEN.md"
          and all((RUNTIME.parent / path).is_file() for path in registry["policies"].values()))

    check_gate_1c_state()
    print("T32: revisão qualitativa registrada na evidência")


def check_gate_1c_state():
    overview_path = ROOT / "docs/architecture/overview.md"
    overview = overview_path.read_text()
    backlog_path = ROOT / "docs/project/backlog.md"
    backlog = backlog_path.read_text()
    metric_contract = json.loads((overview_path.parent / "metric-contract.yaml").read_text())
    state = json.loads((RUNTIME / "state.yaml").read_text())
    decisions_path = ROOT / "docs/project/decisions.md"
    decisions = decisions_path.read_text()
    dag = RUNTIME.parent / "workflows/dag.yaml"
    evidence = json.loads((RUNTIME / "evidence-index.yaml").read_text())["entries"]
    active_review = (
        state["current_gate"] == state["pending_approval"] == "1C"
        and state["active_task"] == "docs/project/backlog.md#t-1c--arquitetura-e-padrões-eng"
        and state["active_agent"] == "ARCH"
        and state["approved_gates"] == {
            "0": "APPROVED", "1A": "APPROVED_WITH_REMARKS", "1B": "APPROVED_WITH_REMARKS",
        }
    )
    for document in (overview_path, backlog_path, decisions_path):
        for target in re.findall(r"\]\(([^)]+)\)", document.read_text()):
            path, _, anchor = target.partition("#")
            if "://" in path:
                continue
            destination = document.parent / path
            if not destination.is_file():
                raise AssertionError(f"{document}: referência inválida {target}")
            if anchor:
                headings = re.findall(r"^#+ (.+)$", destination.read_text(), re.M)
                anchors = [re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings]
                if anchor not in anchors:
                    raise AssertionError(f"{document}: âncora inválida {target}")
    check("T34", metric_contract["catalog_gate"] == "4"
          and set(metric_contract["required_fields"]) == set(
              "metric_id name business_definition formula grain source filters eligibility "
              "null_handling aggregation unit validation limitations".split()
          ) and (active_review or any(gate_1c_human_acceptance(state, entry) for entry in evidence))
          and operational_state_valid(state)
          and "## T-1C — Arquitetura e padrões ENG" in backlog
          and "ADR-001" in decisions and "D-004" in decisions
          and "CSV Raw" in overview and "Processed Parquet" in overview
          and digest(dag) == "fa05b89ab9b0ff38cc74fd93fc1f4fbabf5d38d6f970b031515df0d029a81fb9")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--layout-only", action="store_true")
    mode.add_argument("--gate-1b", action="store_true")
    mode.add_argument("--gate-1b-state", action="store_true", help="Executar T21 e T22")
    mode.add_argument("--gate-1c", action="store_true")
    args = parser.parse_args()
    if args.gate_1c:
        check_gate_1c()
    elif args.gate_1b_state:
        check_gate_1b_state()
    elif args.gate_1b:
        check_gate_1b()
    else:
        main(layout_only=args.layout_only)
