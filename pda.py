from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence


EPSILON = ""


@dataclass(frozen=True)
class Acceptance:
    require_empty_input: bool = True
    accept_by_final_state: bool = True
    require_empty_stack: bool = False


@dataclass(frozen=True)
class Transition:
    from_state: str
    input_symbol: str  # "" means epsilon
    pop_symbol: str  # "" means epsilon (no pop)
    to_state: str
    push_symbols: tuple[str, ...]  # pushed in order; last becomes top


@dataclass(frozen=True)
class PDA:
    states: frozenset[str]
    input_alphabet: frozenset[str]
    stack_alphabet: frozenset[str]
    start_state: str
    accept_states: frozenset[str]
    start_stack_symbol: str
    acceptance: Acceptance
    transitions: tuple[Transition, ...]

    def transitions_from(self, state: str) -> tuple[Transition, ...]:
        return tuple(t for t in self.transitions if t.from_state == state)


class PDAFormatError(ValueError):
    pass


def _as_frozenset_of_str(value, field: str) -> frozenset[str]:
    if not isinstance(value, list) or not all(isinstance(x, str) and x for x in value):
        raise PDAFormatError(f"`{field}` must be a non-empty list of non-empty strings.")
    return frozenset(value)


def pda_from_dict(d: Mapping) -> PDA:
    if not isinstance(d, Mapping):
        raise PDAFormatError("PDA definition must be a JSON object.")

    states = _as_frozenset_of_str(d.get("states"), "states")
    input_alphabet = _as_frozenset_of_str(d.get("input_alphabet"), "input_alphabet")
    stack_alphabet = _as_frozenset_of_str(d.get("stack_alphabet"), "stack_alphabet")

    start_state = d.get("start_state")
    if not isinstance(start_state, str) or not start_state:
        raise PDAFormatError("`start_state` must be a non-empty string.")
    if start_state not in states:
        raise PDAFormatError("`start_state` must be in `states`.")

    accept_states_list = d.get("accept_states")
    if not isinstance(accept_states_list, list) or not all(isinstance(x, str) and x for x in accept_states_list):
        raise PDAFormatError("`accept_states` must be a list of non-empty strings.")
    accept_states = frozenset(accept_states_list)
    if not accept_states.issubset(states):
        raise PDAFormatError("All `accept_states` must be in `states`.")

    start_stack_symbol = d.get("start_stack_symbol")
    if not isinstance(start_stack_symbol, str) or not start_stack_symbol:
        raise PDAFormatError("`start_stack_symbol` must be a non-empty string.")
    if start_stack_symbol not in stack_alphabet:
        raise PDAFormatError("`start_stack_symbol` must be in `stack_alphabet`.")

    acc = d.get("acceptance", {})
    if acc is None:
        acc = {}
    if not isinstance(acc, Mapping):
        raise PDAFormatError("`acceptance` must be an object.")
    acceptance = Acceptance(
        require_empty_input=bool(acc.get("require_empty_input", True)),
        accept_by_final_state=bool(acc.get("accept_by_final_state", True)),
        require_empty_stack=bool(acc.get("require_empty_stack", False)),
    )

    raw_transitions = d.get("transitions")
    if not isinstance(raw_transitions, list):
        raise PDAFormatError("`transitions` must be a list.")

    transitions: list[Transition] = []
    for i, t in enumerate(raw_transitions):
        if not isinstance(t, Mapping):
            raise PDAFormatError(f"Transition #{i} must be an object.")
        from_state = t.get("from")
        to_state = t.get("to")
        input_symbol = t.get("input", EPSILON)
        pop_symbol = t.get("pop", EPSILON)
        push = t.get("push", [])

        if not isinstance(from_state, str) or not from_state:
            raise PDAFormatError(f"Transition #{i}: `from` must be a non-empty string.")
        if not isinstance(to_state, str) or not to_state:
            raise PDAFormatError(f"Transition #{i}: `to` must be a non-empty string.")
        if from_state not in states or to_state not in states:
            raise PDAFormatError(f"Transition #{i}: `from`/`to` must be in `states`.")

        if not isinstance(input_symbol, str):
            raise PDAFormatError(f"Transition #{i}: `input` must be a string (or \"\" for epsilon).")
        if input_symbol != EPSILON and input_symbol not in input_alphabet:
            raise PDAFormatError(f"Transition #{i}: `input` must be in `input_alphabet` (or \"\").")

        if not isinstance(pop_symbol, str):
            raise PDAFormatError(f"Transition #{i}: `pop` must be a string (or \"\" for epsilon).")
        if pop_symbol != EPSILON and pop_symbol not in stack_alphabet:
            raise PDAFormatError(f"Transition #{i}: `pop` must be in `stack_alphabet` (or \"\").")

        if not isinstance(push, list) or not all(isinstance(x, str) and x for x in push):
            raise PDAFormatError(f"Transition #{i}: `push` must be a list of non-empty strings (or []).")
        if any(sym not in stack_alphabet for sym in push):
            raise PDAFormatError(f"Transition #{i}: all `push` symbols must be in `stack_alphabet`.")

        transitions.append(
            Transition(
                from_state=from_state,
                input_symbol=input_symbol,
                pop_symbol=pop_symbol,
                to_state=to_state,
                push_symbols=tuple(push),
            )
        )

    return PDA(
        states=states,
        input_alphabet=input_alphabet,
        stack_alphabet=stack_alphabet,
        start_state=start_state,
        accept_states=accept_states,
        start_stack_symbol=start_stack_symbol,
        acceptance=acceptance,
        transitions=tuple(transitions),
    )


def pda_to_dict(pda: PDA) -> dict:
    return {
        "states": sorted(pda.states),
        "input_alphabet": sorted(pda.input_alphabet),
        "stack_alphabet": sorted(pda.stack_alphabet),
        "start_state": pda.start_state,
        "accept_states": sorted(pda.accept_states),
        "start_stack_symbol": pda.start_stack_symbol,
        "acceptance": {
            "require_empty_input": pda.acceptance.require_empty_input,
            "accept_by_final_state": pda.acceptance.accept_by_final_state,
            "require_empty_stack": pda.acceptance.require_empty_stack,
        },
        "transitions": [
            {
                "from": t.from_state,
                "input": t.input_symbol,
                "pop": t.pop_symbol,
                "to": t.to_state,
                "push": list(t.push_symbols),
            }
            for t in pda.transitions
        ],
    }

