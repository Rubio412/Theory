// PDA Constructor & Simulator (Web)
// Pure client-side implementation: JSON PDA parsing, nondeterministic simulation, Sipser-style PDA->CFG.

const EPS = "";

function $(sel) {
  return document.querySelector(sel);
}

function setStatus(msg) {
  $("#status").textContent = msg;
}

function showValidation(msg, ok) {
  const el = $("#validation");
  el.textContent = (ok ? "OK\n\n" : "ERROR\n\n") + msg;
  el.style.borderColor = ok ? "rgba(124,255,178,.25)" : "rgba(255,123,123,.35)";
}

function jsonPretty(text) {
  const obj = JSON.parse(text);
  return JSON.stringify(obj, null, 2);
}

function stackToStr(stack) {
  return stack.join(" ");
}

function parsePdaObject(d) {
  if (!d || typeof d !== "object") throw new Error("PDA definition must be a JSON object.");

  const states = asNonEmptyStringSet(d.states, "`states`");
  const inputAlphabet = asNonEmptyStringSet(d.input_alphabet, "`input_alphabet`");
  const stackAlphabet = asNonEmptyStringSet(d.stack_alphabet, "`stack_alphabet`");

  const startState = mustNonEmptyString(d.start_state, "`start_state`");
  if (!states.has(startState)) throw new Error("`start_state` must be in `states`.");

  const acceptStates = asStringSet(d.accept_states, "`accept_states`");
  for (const s of acceptStates) if (!states.has(s)) throw new Error("All `accept_states` must be in `states`.");

  const startStackSymbol = mustNonEmptyString(d.start_stack_symbol, "`start_stack_symbol`");
  if (!stackAlphabet.has(startStackSymbol)) throw new Error("`start_stack_symbol` must be in `stack_alphabet`.");

  const acc = d.acceptance ?? {};
  if (acc && typeof acc !== "object") throw new Error("`acceptance` must be an object.");
  const acceptance = {
    require_empty_input: !!(acc.require_empty_input ?? true),
    accept_by_final_state: !!(acc.accept_by_final_state ?? true),
    require_empty_stack: !!(acc.require_empty_stack ?? false),
  };

  if (!Array.isArray(d.transitions)) throw new Error("`transitions` must be a list.");
  const transitions = d.transitions.map((t, i) => parseTransition(t, i, states, inputAlphabet, stackAlphabet));

  // Build index for fast transitions_from
  const byFrom = new Map();
  for (const t of transitions) {
    if (!byFrom.has(t.from)) byFrom.set(t.from, []);
    byFrom.get(t.from).push(t);
  }

  return {
    states,
    inputAlphabet,
    stackAlphabet,
    startState,
    acceptStates,
    startStackSymbol,
    acceptance,
    transitions,
    byFrom,
  };
}

function parseTransition(t, i, states, inputAlphabet, stackAlphabet) {
  if (!t || typeof t !== "object") throw new Error(`Transition #${i} must be an object.`);
  const from = mustNonEmptyString(t.from, `Transition #${i}: \`from\``);
  const to = mustNonEmptyString(t.to, `Transition #${i}: \`to\``);
  if (!states.has(from) || !states.has(to)) throw new Error(`Transition #${i}: \`from\`/\`to\` must be in \`states\`.`);

  const input = typeof t.input === "string" ? t.input : EPS;
  const pop = typeof t.pop === "string" ? t.pop : EPS;
  const push = Array.isArray(t.push) ? t.push : [];

  if (input !== EPS && !inputAlphabet.has(input)) throw new Error(`Transition #${i}: \`input\` must be in \`input_alphabet\` (or "").`);
  if (pop !== EPS && !stackAlphabet.has(pop)) throw new Error(`Transition #${i}: \`pop\` must be in \`stack_alphabet\` (or "").`);
  if (!Array.isArray(push) || !push.every((x) => typeof x === "string" && x.length > 0)) {
    throw new Error(`Transition #${i}: \`push\` must be a list of non-empty strings (or []).`);
  }
  if (push.some((x) => !stackAlphabet.has(x))) throw new Error(`Transition #${i}: all \`push\` symbols must be in \`stack_alphabet\`.`);

  return { from, to, input, pop, push: [...push] };
}

function asNonEmptyStringSet(v, name) {
  if (!Array.isArray(v) || v.length === 0 || !v.every((x) => typeof x === "string" && x.length > 0)) {
    throw new Error(`${name} must be a non-empty list of non-empty strings.`);
  }
  return new Set(v);
}

function asStringSet(v, name) {
  if (!Array.isArray(v) || !v.every((x) => typeof x === "string" && x.length > 0)) {
    throw new Error(`${name} must be a list of non-empty strings.`);
  }
  return new Set(v);
}

function mustNonEmptyString(v, name) {
  if (typeof v !== "string" || v.length === 0) throw new Error(`${name} must be a non-empty string.`);
  return v;
}

function summarizePda(pda) {
  const a = pda.acceptance;
  return [
    `States: ${pda.states.size}`,
    `Σ: [${[...pda.inputAlphabet].sort().join(", ")}]`,
    `Γ: [${[...pda.stackAlphabet].sort().join(", ")}]`,
    `Start: ${pda.startState}`,
    `Accept: [${[...pda.acceptStates].sort().join(", ")}]`,
    `Start stack symbol: ${pda.startStackSymbol}`,
    `Acceptance: empty_input=${a.require_empty_input}, final_state=${a.accept_by_final_state}, empty_stack=${a.require_empty_stack}`,
    `Transitions: ${pda.transitions.length}`,
  ].join("\n");
}

// ---------------- Simulation (BFS) ----------------

function configKey(c) {
  // Stack can be large; still okay for course sizes.
  return `${c.state}|${c.i}|${c.stack.join(",")}`;
}

function isAccepting(pda, w, c) {
  const a = pda.acceptance;
  if (a.require_empty_input && c.i !== w.length) return false;
  if (a.require_empty_stack && c.stack.length !== 0) return false;
  if (a.accept_by_final_state && !pda.acceptStates.has(c.state)) return false;
  return true;
}

function simulatePda(pda, w, { maxSteps = 200000, maxStack = 200, maxConfigs = 200000 } = {}) {
  const init = { state: pda.startState, i: 0, stack: [pda.startStackSymbol] };
  const initKey = configKey(init);

  const parent = new Map(); // key -> {prevKey, transition, config}
  parent.set(initKey, { prevKey: null, transition: null, config: init });

  if (isAccepting(pda, w, init)) {
    return { accepted: true, explored: 1, maxFrontier: 1, path: reconstructPath(initKey, parent) };
  }

  const q = [init];
  const visited = new Set([initKey]);

  let explored = 0;
  let maxFrontier = 1;

  while (q.length && explored < maxSteps && visited.size < maxConfigs) {
    maxFrontier = Math.max(maxFrontier, q.length);
    const c = q.shift();
    explored++;

    const outs = pda.byFrom.get(c.state) ?? [];
    for (const t of outs) {
      // input match
      let newI = c.i;
      if (t.input !== EPS) {
        if (c.i >= w.length || w[c.i] !== t.input) continue;
        newI = c.i + 1;
      }

      // pop match
      let newStack = c.stack;
      if (t.pop !== EPS) {
        if (newStack.length === 0 || newStack[newStack.length - 1] !== t.pop) continue;
        newStack = newStack.slice(0, newStack.length - 1);
      }

      // push
      if (t.push.length) newStack = newStack.concat(t.push);
      if (newStack.length > maxStack) continue;

      const nxt = { state: t.to, i: newI, stack: newStack };
      const k = configKey(nxt);
      if (visited.has(k)) continue;
      visited.add(k);
      parent.set(k, { prevKey: configKey(c), transition: t, config: nxt });

      if (isAccepting(pda, w, nxt)) {
        return { accepted: true, explored, maxFrontier, path: reconstructPath(k, parent) };
      }
      q.push(nxt);
    }
  }

  return { accepted: false, explored, maxFrontier, path: [] };
}

function reconstructPath(acceptKey, parent) {
  const steps = [];
  let cur = acceptKey;
  while (cur) {
    const node = parent.get(cur);
    steps.push({ config: node.config, transition: node.transition });
    cur = node.prevKey;
  }
  steps.reverse();
  if (steps.length) steps[0].transition = null;
  return steps;
}

function formatTransitionShort(t) {
  if (!t) return "INIT";
  const a = t.input === EPS ? "ε" : t.input;
  const pop = t.pop === EPS ? "ε" : t.pop;
  const push = t.push.length ? t.push.join("") : "ε";
  return `(${t.from}, ${a}, ${pop})→(${t.to}, ${push})`;
}

// ---------------- PDA -> CFG (Sipser-style) ----------------

const HELPER_STACK = "#";

function freshState(existing, base) {
  if (!existing.has(base)) return base;
  let i = 1;
  while (existing.has(`${base}_${i}`)) i++;
  return `${base}_${i}`;
}

function preprocessForCfg(pda) {
  const states = new Set([...pda.states]);
  const stackAlphabet = new Set([...pda.stackAlphabet]);

  let bottom = "Z0";
  while (stackAlphabet.has(bottom)) bottom = bottom + "0";
  stackAlphabet.add(bottom);

  let helper = HELPER_STACK;
  while (stackAlphabet.has(helper)) helper = helper + "#";
  stackAlphabet.add(helper);

  const qStart = freshState(states, "q_start");
  states.add(qStart);
  const qAccept = freshState(states, "q_accept");
  states.add(qAccept);
  const qPop = freshState(states, "q_pop");
  states.add(qPop);

  const transitions = [];

  // new start: pop bottom, push bottom + old start stack symbol
  transitions.push({ from: qStart, input: EPS, pop: bottom, to: pda.startState, push: [bottom, pda.startStackSymbol] });

  // redirect old accept states to qPop (using pop ε; standardized later)
  for (const f of pda.acceptStates) transitions.push({ from: f, input: EPS, pop: EPS, to: qPop, push: [] });

  // pop-all: pop any symbol
  for (const A of stackAlphabet) transitions.push({ from: qPop, input: EPS, pop: A, to: qPop, push: [] });
  // move to single accept (pop ε; standardized later)
  transitions.push({ from: qPop, input: EPS, pop: EPS, to: qAccept, push: [] });

  // copy original transitions
  for (const t of pda.transitions) transitions.push({ ...t });

  const interim = {
    states,
    inputAlphabet: new Set([...pda.inputAlphabet]),
    stackAlphabet,
    startState: qStart,
    acceptStates: new Set([qAccept]),
    startStackSymbol: bottom,
    acceptance: { require_empty_input: true, accept_by_final_state: true, require_empty_stack: true },
    transitions,
  };

  const standardized = standardize(interim, helper);
  // rebuild index
  const byFrom = new Map();
  for (const t of standardized.transitions) {
    if (!byFrom.has(t.from)) byFrom.set(t.from, []);
    byFrom.get(t.from).push(t);
  }
  standardized.byFrom = byFrom;
  return { pda: standardized, qAccept, bottom };
}

function standardize(pda, helperSymbol) {
  const states = new Set([...pda.states]);
  const Gamma = [...pda.stackAlphabet].sort();

  const out = [];

  // helper-pop transitions for every state
  for (const q of states) out.push({ from: q, input: EPS, pop: helperSymbol, to: q, push: [] });

  function* expandPopEps(t) {
    if (t.pop !== EPS) {
      yield t;
      return;
    }
    // Expand ε-pop into: pop A and push A + original push (net effect preserves stack, plus push).
    for (const A of Gamma) {
      yield { from: t.from, input: t.input, pop: A, to: t.to, push: [A, ...t.push] };
    }
  }

  function* chainPush(t) {
    const k = t.push.length;
    if (k === 0 || k === 2) {
      yield t;
      return;
    }
    if (k === 1) {
      yield { from: t.from, input: t.input, pop: t.pop, to: t.to, push: [t.push[0], helperSymbol] };
      return;
    }
    // k > 2: chain
    const symbols = [...t.push];
    const mid = freshState(states, "q_mid");
    states.add(mid);
    yield { from: t.from, input: t.input, pop: t.pop, to: mid, push: [symbols[0], symbols[1]] };
    let cur = mid;
    let rem = symbols.slice(2);
    while (rem.length > 2) {
      const nxt = freshState(states, "q_mid");
      states.add(nxt);
      yield { from: cur, input: EPS, pop: helperSymbol, to: nxt, push: [rem[0], rem[1]] };
      rem = rem.slice(2);
      cur = nxt;
    }
    if (rem.length === 2) yield { from: cur, input: EPS, pop: helperSymbol, to: t.to, push: [rem[0], rem[1]] };
    if (rem.length === 1) yield { from: cur, input: EPS, pop: helperSymbol, to: t.to, push: [rem[0], helperSymbol] };
  }

  for (const t0 of pda.transitions) {
    for (const t1 of expandPopEps(t0)) {
      for (const t2 of chainPush(t1)) out.push(t2);
    }
  }

  return { ...pda, states, transitions: out };
}

function pdaToCfgSipser(pda) {
  const { pda: p2, qAccept, bottom } = preprocessForCfg(pda);
  const Q = [...p2.states].sort();
  const Gamma = [...p2.stackAlphabet].sort();

  const varName = (p, A, q) => `[${p} ${A} ${q}]`;
  const variables = new Set();
  for (const p of Q) for (const A of Gamma) for (const q of Q) variables.add(varName(p, A, q));
  const start = varName(p2.startState, bottom, qAccept);

  const prods = [];
  for (const t of p2.transitions) {
    if (t.pop === EPS) continue; // should not happen after standardization
    const a = t.input;

    if (t.push.length === 0) {
      const lhs = varName(t.from, t.pop, t.to);
      const rhs = a === EPS ? ["ε"] : [a];
      prods.push([lhs, rhs]);
    } else if (t.push.length === 2) {
      const [B, C] = t.push;
      for (const s of Q) {
        for (const q of Q) {
          const lhs = varName(t.from, t.pop, q);
          const rhs = [];
          if (a !== EPS) rhs.push(a);
          rhs.push(varName(t.to, B, s));
          rhs.push(varName(s, C, q));
          if (rhs.length === 0) rhs.push("ε");
          prods.push([lhs, rhs]);
        }
      }
    }
  }

  // dedupe
  const seen = new Set();
  const deduped = [];
  for (const [lhs, rhs] of prods) {
    const key = lhs + "->" + rhs.join(" ");
    if (seen.has(key)) continue;
    seen.add(key);
    deduped.push([lhs, rhs]);
  }

  // group by lhs
  const byLhs = new Map();
  for (const [lhs, rhs] of deduped) {
    if (!byLhs.has(lhs)) byLhs.set(lhs, []);
    byLhs.get(lhs).push(rhs);
  }

  const lines = [];
  lines.push(`Start: ${start}`);
  lines.push("");
  for (const lhs of [...byLhs.keys()].sort()) {
    const alts = byLhs.get(lhs).map((rhs) => rhs.join(" "));
    lines.push(`${lhs} -> ${alts.join(" | ")}`);
  }
  return lines.join("\n");
}

// ---------------- UI wiring ----------------

let cachedPda = null;
let dirty = false;

function setDirty(on) {
  dirty = on;
  $("#dirtyFlag").textContent = on ? "Unsaved edits" : "";
}

function getJsonText() {
  return $("#defJson").value.trim();
}

function setJsonText(s) {
  $("#defJson").value = s;
  setDirty(false);
}

function getPda() {
  const raw = getJsonText();
  if (!raw) throw new Error("Definition text is empty.");
  const obj = JSON.parse(raw);
  return parsePdaObject(obj);
}

function updateSummary(pda) {
  $("#summary").textContent = summarizePda(pda);
}

function selectTab(name) {
  for (const b of document.querySelectorAll(".tab")) {
    const is = b.dataset.tab === name;
    b.classList.toggle("active", is);
    b.setAttribute("aria-selected", is ? "true" : "false");
  }
  for (const p of document.querySelectorAll(".panel")) p.classList.remove("active");
  $(`#tab-${name}`).classList.add("active");
}

function clearTrace() {
  $("#traceBody").innerHTML = "";
  $("#stepDetail").textContent = "";
  $("#simResult").textContent = "";
}

function renderTrace(path, w) {
  const body = $("#traceBody");
  body.innerHTML = "";
  path.forEach((step, idx) => {
    const tr = document.createElement("tr");
    tr.dataset.idx = String(idx);
    const c = step.config;
    const remaining = w.slice(c.i);
    const trans = formatTransitionShort(step.transition);
    const cells = [
      String(idx),
      trans,
      c.state,
      remaining,
      stackToStr(c.stack),
    ];
    for (let j = 0; j < cells.length; j++) {
      const td = document.createElement("td");
      td.textContent = cells[j];
      if (j === 0) td.className = "col-step";
      if (j === 2) td.className = "col-state";
      tr.appendChild(td);
    }
    tr.addEventListener("click", () => selectTraceRow(idx, step, w));
    body.appendChild(tr);
  });
  if (path.length) selectTraceRow(0, path[0], w);
}

function selectTraceRow(idx, step, w) {
  for (const row of document.querySelectorAll("#traceBody tr")) {
    row.classList.toggle("selected", row.dataset.idx === String(idx));
  }
  const c = step.config;
  const remaining = w.slice(c.i);
  const trans = step.transition ? formatTransitionShort(step.transition) : "INIT";
  $("#stepDetail").textContent =
    `Step ${idx}\n` +
    `Transition: ${trans}\n` +
    `State: ${c.state}\n` +
    `Remaining input: '${remaining}'\n` +
    `Stack: ${stackToStr(c.stack)}\n`;
}

function downloadText(filename, text) {
  const blob = new Blob([text], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

async function loadExample(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`Could not load example: ${path}`);
  const text = await res.text();
  setJsonText(text);
  cachedPda = null;
  showValidation(`Loaded example: ${path}\nClick Validate, then Simulate.`, true);
  setStatus(`Loaded example ${path}`);
  updateSummaryFromText();
}

function updateSummaryFromText() {
  try {
    const p = getPda();
    cachedPda = p;
    updateSummary(p);
  } catch {
    $("#summary").textContent = "";
  }
}

function wire() {
  // Tabs
  document.querySelectorAll(".tab").forEach((b) => {
    b.addEventListener("click", () => selectTab(b.dataset.tab));
  });

  // Dropdown
  const dd = document.querySelector(".dropdown");
  $("#btnExamples").addEventListener("click", () => dd.classList.toggle("open"));
  document.addEventListener("click", (e) => {
    if (!dd.contains(e.target)) dd.classList.remove("open");
  });
  document.querySelectorAll(".menu-item").forEach((b) => {
    b.addEventListener("click", async () => {
      dd.classList.remove("open");
      try {
        await loadExample(b.dataset.example);
      } catch (e) {
        showValidation(String(e?.message ?? e), false);
      }
    });
  });

  // JSON editor dirty flag
  $("#defJson").addEventListener("input", () => {
    setDirty(true);
    cachedPda = null;
    updateSummaryFromText();
  });

  // Open file
  $("#fileInput").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    setJsonText(text);
    cachedPda = null;
    showValidation(`Loaded: ${file.name}\nClick Validate to parse.`, true);
    setStatus(`Loaded ${file.name}`);
    updateSummaryFromText();
    e.target.value = "";
  });

  // Save JSON
  $("#btnSave").addEventListener("click", () => {
    try {
      const pretty = jsonPretty(getJsonText());
      downloadText("pda.json", pretty);
      setDirty(false);
      setStatus("Saved JSON (download).");
    } catch (e) {
      showValidation(String(e?.message ?? e), false);
      setStatus("Save failed.");
    }
  });

  // Validate
  const doValidate = () => {
    try {
      const p = cachedPda ?? getPda();
      cachedPda = p;
      showValidation("Definition parsed and validated successfully.", true);
      updateSummary(p);
      setStatus("PDA validated.");
    } catch (e) {
      showValidation(String(e?.message ?? e), false);
      setStatus("Invalid PDA definition.");
    }
  };
  $("#btnValidate").addEventListener("click", doValidate);
  $("#qaValidate").addEventListener("click", doValidate);

  // Pretty
  const doPretty = () => {
    try {
      setJsonText(jsonPretty(getJsonText()));
      setStatus("JSON formatted.");
      showValidation("JSON formatted.", true);
      updateSummaryFromText();
    } catch (e) {
      showValidation(String(e?.message ?? e), false);
      setStatus("JSON error.");
    }
  };
  $("#btnPretty").addEventListener("click", doPretty);

  // Simulate
  const doSim = () => {
    clearTrace();
    let p;
    try {
      p = cachedPda ?? getPda();
      cachedPda = p;
    } catch (e) {
      showValidation(String(e?.message ?? e), false);
      setStatus("Invalid PDA definition.");
      selectTab("def");
      return;
    }

    const w = $("#inputW").value ?? "";
    const maxSteps = Number($("#maxSteps").value || 200000);
    const maxStack = Number($("#maxStack").value || 200);
    setStatus("Simulation running…");

    const res = simulatePda(p, w, { maxSteps, maxStack });
    const status = res.accepted ? "ACCEPTED" : "REJECTED";
    $("#simResult").textContent =
      `${status}\n` +
      `explored=${res.explored}\n` +
      `max_frontier=${res.maxFrontier}\n` +
      `path_len=${res.path.length}\n`;

    if (res.accepted) {
      renderTrace(res.path, w);
    } else {
      $("#traceBody").innerHTML = `<tr><td class="col-step"></td><td>No accepting computation found within limits.</td><td class="col-state"></td><td></td><td></td></tr>`;
    }
    setStatus(`Simulation ${status.toLowerCase()}.`);
    updateSummary(p);
    selectTab("sim");
  };
  $("#btnSim").addEventListener("click", doSim);
  $("#qaSim").addEventListener("click", doSim);
  $("#btnRunSim").addEventListener("click", doSim);
  $("#btnClearTrace").addEventListener("click", () => {
    clearTrace();
    setStatus("Trace cleared.");
  });

  // CFG
  const doCfg = () => {
    let p;
    try {
      p = cachedPda ?? getPda();
      cachedPda = p;
    } catch (e) {
      showValidation(String(e?.message ?? e), false);
      setStatus("Invalid PDA definition.");
      selectTab("def");
      return;
    }
    try {
      const cfgText = pdaToCfgSipser(p);
      $("#cfgOut").value = cfgText;
      setStatus("CFG generated.");
      selectTab("cfg");
    } catch (e) {
      showValidation(String(e?.message ?? e), false);
      setStatus("Conversion failed.");
    }
  };
  $("#btnCfg").addEventListener("click", doCfg);
  $("#qaCfg").addEventListener("click", doCfg);
  $("#btnGenCfg").addEventListener("click", doCfg);
  $("#btnClearCfg").addEventListener("click", () => {
    $("#cfgOut").value = "";
    setStatus("CFG cleared.");
  });
  $("#btnCopyCfg").addEventListener("click", async () => {
    const text = $("#cfgOut").value.trim();
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setStatus("CFG copied to clipboard.");
    } catch {
      // fallback
      $("#cfgOut").select();
      document.execCommand("copy");
      setStatus("CFG copied (fallback).");
    }
  });

  // Keyboard shortcuts
  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey && e.key.toLowerCase() === "o") {
      e.preventDefault();
      $("#fileInput").click();
    } else if (e.ctrlKey && e.key.toLowerCase() === "s") {
      e.preventDefault();
      $("#btnSave").click();
    } else if (e.ctrlKey && e.key === "Enter") {
      e.preventDefault();
      doValidate();
    } else if (e.key === "F5") {
      e.preventDefault();
      doSim();
    } else if (e.key === "F6") {
      e.preventDefault();
      doCfg();
    }
  });
}

async function main() {
  wire();
  setStatus("Loading example…");
  try {
    await loadExample("../examples/anbn.json");
    showValidation("Loaded default example. Click Validate, then Simulate.", true);
  } catch {
    setJsonText("{\n  \"states\": [],\n  \"input_alphabet\": [],\n  \"stack_alphabet\": [],\n  \"start_state\": \"\",\n  \"accept_states\": [],\n  \"start_stack_symbol\": \"\",\n  \"transitions\": []\n}\n");
    showValidation("Could not auto-load examples. Serve this folder with a local web server.", false);
    setStatus("Ready (no example loaded).");
  }
}

main();

