from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

from pda import EPSILON, PDA, Transition


@dataclass(frozen=True)
class Configuration:
    state: str
    input_index: int
    stack: tuple[str, ...]  # top is last element


@dataclass(frozen=True)
class Step:
    config: Configuration
    transition: Optional[Transition]  # None for initial


@dataclass(frozen=True)
class SimulationResult:
    accepted: bool
    explored: int
    max_frontier: int
    accepting_path: tuple[Step, ...]  # empty if rejected


def _stack_str(stack: tuple[str, ...]) -> str:
    return "[" + " ".join(stack) + "]"


def format_step(step: Step, w: str) -> str:
    c = step.config
    remaining = w[c.input_index :]
    if step.transition is None:
        return f"INIT  state={c.state}  input='{remaining}'  stack={_stack_str(c.stack)}"
    t = step.transition
    a = t.input_symbol if t.input_symbol != EPSILON else "ε"
    pop = t.pop_symbol if t.pop_symbol != EPSILON else "ε"
    push = " ".join(t.push_symbols) if t.push_symbols else "ε"
    return (
        f"({t.from_state}, {a}, {pop}) → ({t.to_state}, push={push})"
        f"    => state={c.state} input='{remaining}' stack={_stack_str(c.stack)}"
    )


def simulate(
    pda: PDA,
    w: str,
    *,
    max_steps: int = 200_000,
    max_stack: int = 200,
    max_configs: int = 200_000,
) -> SimulationResult:
    """
    Breadth-first search over configurations to find any accepting branch.
    Uses visited-set pruning; still safe for typical course PDAs with eps loops.
    """

    def is_accepting(c: Configuration) -> bool:
        if pda.acceptance.require_empty_input and c.input_index != len(w):
            return False
        if pda.acceptance.require_empty_stack and len(c.stack) != 0:
            return False
        if pda.acceptance.accept_by_final_state and c.state not in pda.accept_states:
            return False
        return True

    init = Configuration(state=pda.start_state, input_index=0, stack=(pda.start_stack_symbol,))
    if is_accepting(init):
        return SimulationResult(
            accepted=True,
            explored=1,
            max_frontier=1,
            accepting_path=(Step(config=init, transition=None),),
        )

    frontier: List[Configuration] = [init]
    parent: Dict[Configuration, Tuple[Optional[Configuration], Optional[Transition]]] = {
        init: (None, None)
    }
    visited = set([init])

    explored = 0
    max_frontier = 1

    while frontier and explored < max_steps and len(visited) < max_configs:
        max_frontier = max(max_frontier, len(frontier))
        c = frontier.pop(0)
        explored += 1

        for t in pda.transitions_from(c.state):
            # input match
            if t.input_symbol == EPSILON:
                new_index = c.input_index
            else:
                if c.input_index >= len(w) or w[c.input_index] != t.input_symbol:
                    continue
                new_index = c.input_index + 1

            # stack pop match
            stack = c.stack
            if t.pop_symbol == EPSILON:
                new_stack = stack
            else:
                if not stack or stack[-1] != t.pop_symbol:
                    continue
                new_stack = stack[:-1]

            # push (in order; last becomes top)
            if t.push_symbols:
                new_stack = new_stack + t.push_symbols

            if len(new_stack) > max_stack:
                continue

            nxt = Configuration(state=t.to_state, input_index=new_index, stack=new_stack)
            if nxt in visited:
                continue
            visited.add(nxt)
            parent[nxt] = (c, t)

            if is_accepting(nxt):
                return SimulationResult(
                    accepted=True,
                    explored=explored,
                    max_frontier=max_frontier,
                    accepting_path=_reconstruct_path(nxt, parent),
                )

            frontier.append(nxt)

    return SimulationResult(accepted=False, explored=explored, max_frontier=max_frontier, accepting_path=())


def _reconstruct_path(
    accept_config: Configuration,
    parent: Dict[Configuration, Tuple[Optional[Configuration], Optional[Transition]]],
) -> tuple[Step, ...]:
    path: List[Step] = []
    cur: Optional[Configuration] = accept_config
    while cur is not None:
        prev, tr = parent[cur]
        path.append(Step(config=cur, transition=tr))
        cur = prev
    path.reverse()
    # first step corresponds to initial config; ensure transition None there
    if path:
        path[0] = Step(config=path[0].config, transition=None)
    return tuple(path)

