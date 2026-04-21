from __future__ import annotations

import json
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from cfg import format_cfg, pda_to_cfg_sipser
from pda import PDAFormatError, pda_from_dict, pda_to_dict
from simulator import Step, format_step, simulate


APP_TITLE = "PDA Constructor & Simulator"


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.minsize(980, 640)
        self.geometry("1180x760")

        self._pda_cache = None
        self._last_cfg_text = ""

        self._configure_style()
        self._build_ui()
        self._load_example_on_start()

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        # Prefer a modern built-in theme available on Windows.
        for theme in ("vista", "clam"):
            if theme in style.theme_names():
                style.theme_use(theme)
                break

        default_font = ("Segoe UI", 10)
        self.option_add("*Font", default_font)
        style.configure("TNotebook.Tab", padding=(12, 7))
        style.configure("Toolbar.TFrame", padding=(8, 6))
        style.configure("Status.TLabel", padding=(10, 6))

    def _build_ui(self) -> None:
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        self._build_menu()
        self._build_toolbar()

        nb = ttk.Notebook(self)
        nb.grid(row=1, column=0, sticky="nsew")

        self.tab_define = ttk.Frame(nb)
        self.tab_sim = ttk.Frame(nb)
        self.tab_cfg = ttk.Frame(nb)

        nb.add(self.tab_define, text="Definition (JSON)")
        nb.add(self.tab_sim, text="Simulate")
        nb.add(self.tab_cfg, text="PDA → CFG")

        self._build_define_tab()
        self._build_sim_tab()
        self._build_cfg_tab()

        self.status = ttk.Label(self, text="Ready.", style="Status.TLabel", anchor="w")
        self.status.grid(row=2, column=0, sticky="ew")

    def _build_menu(self) -> None:
        m = tk.Menu(self)
        self.config(menu=m)

        file_m = tk.Menu(m, tearoff=False)
        m.add_cascade(label="File", menu=file_m)
        file_m.add_command(label="Open PDA JSON…", command=self._load_json, accelerator="Ctrl+O")
        file_m.add_command(label="Save PDA JSON…", command=self._save_json, accelerator="Ctrl+S")
        file_m.add_separator()
        file_m.add_command(label="Exit", command=self.destroy)

        ex_m = tk.Menu(m, tearoff=False)
        m.add_cascade(label="Examples", menu=ex_m)
        ex_m.add_command(label="a^n b^n", command=lambda: self._load_example("examples/anbn.json"))
        ex_m.add_command(label="Balanced parentheses", command=lambda: self._load_example("examples/parentheses.json"))
        ex_m.add_command(label="Palindrome (w w^R) over {a,b}", command=lambda: self._load_example("examples/palindrome_wwr.json"))

        act_m = tk.Menu(m, tearoff=False)
        m.add_cascade(label="Actions", menu=act_m)
        act_m.add_command(label="Validate PDA", command=self._validate, accelerator="Ctrl+Enter")
        act_m.add_command(label="Pretty Print JSON", command=self._pretty_print)
        act_m.add_separator()
        act_m.add_command(label="Run Simulation", command=self._run_sim, accelerator="F5")
        act_m.add_command(label="Generate CFG", command=self._gen_cfg, accelerator="F6")

        help_m = tk.Menu(m, tearoff=False)
        m.add_cascade(label="Help", menu=help_m)
        help_m.add_command(label="About", command=self._about)

        self.bind_all("<Control-o>", lambda _e: self._load_json())
        self.bind_all("<Control-s>", lambda _e: self._save_json())
        self.bind_all("<Control-Return>", lambda _e: self._validate())
        self.bind_all("<F5>", lambda _e: self._run_sim())
        self.bind_all("<F6>", lambda _e: self._gen_cfg())

    def _build_toolbar(self) -> None:
        tb = ttk.Frame(self, style="Toolbar.TFrame")
        tb.grid(row=0, column=0, sticky="ew")
        tb.columnconfigure(99, weight=1)

        ttk.Button(tb, text="Open…", command=self._load_json).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(tb, text="Save…", command=self._save_json).grid(row=0, column=1, padx=(0, 12))
        ttk.Button(tb, text="Validate", command=self._validate).grid(row=0, column=2, padx=(0, 6))
        ttk.Button(tb, text="Pretty", command=self._pretty_print).grid(row=0, column=3, padx=(0, 12))
        ttk.Button(tb, text="Simulate (F5)", command=self._run_sim).grid(row=0, column=4, padx=(0, 6))
        ttk.Button(tb, text="CFG (F6)", command=self._gen_cfg).grid(row=0, column=5, padx=(0, 12))

        self.toolbar_hint = ttk.Label(tb, text="Tip: Load an example from the Examples menu.", anchor="w")
        self.toolbar_hint.grid(row=0, column=99, sticky="ew")

    def _build_define_tab(self) -> None:
        f = self.tab_define
        f.rowconfigure(0, weight=1)
        f.columnconfigure(0, weight=1)

        paned = ttk.Panedwindow(f, orient="horizontal")
        paned.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        left = ttk.Frame(paned)
        right = ttk.Frame(paned, width=320)
        paned.add(left, weight=4)
        paned.add(right, weight=1)

        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        hdr = ttk.Frame(left)
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        hdr.columnconfigure(1, weight=1)
        ttk.Label(hdr, text="PDA definition (JSON)", font=("Segoe UI", 11, "bold")).grid(row=0, column=0, sticky="w")
        self.json_dirty = ttk.Label(hdr, text="", foreground="#666")
        self.json_dirty.grid(row=0, column=1, sticky="e")

        self.def_text = tk.Text(left, wrap="none", undo=True)
        self.def_text.grid(row=1, column=0, sticky="nsew")
        self.def_text.bind("<<Modified>>", self._on_json_modified)

        y = ttk.Scrollbar(left, command=self.def_text.yview)
        y.grid(row=1, column=1, sticky="ns")
        self.def_text.configure(yscrollcommand=y.set)

        x = ttk.Scrollbar(left, command=self.def_text.xview, orient="horizontal")
        x.grid(row=2, column=0, sticky="ew")
        self.def_text.configure(xscrollcommand=x.set)

        right.rowconfigure(1, weight=1)
        right.rowconfigure(3, weight=1)
        right.columnconfigure(0, weight=1)

        ttk.Label(right, text="Quick actions", font=("Segoe UI", 11, "bold")).grid(row=0, column=0, sticky="w")
        actions = ttk.Frame(right)
        actions.grid(row=1, column=0, sticky="new", pady=(6, 12))
        actions.columnconfigure(0, weight=1)
        ttk.Button(actions, text="Validate PDA (Ctrl+Enter)", command=self._validate).grid(row=0, column=0, sticky="ew", pady=3)
        ttk.Button(actions, text="Pretty Print JSON", command=self._pretty_print).grid(row=1, column=0, sticky="ew", pady=3)
        ttk.Button(actions, text="Simulate (F5)", command=self._run_sim).grid(row=2, column=0, sticky="ew", pady=3)
        ttk.Button(actions, text="Generate CFG (F6)", command=self._gen_cfg).grid(row=3, column=0, sticky="ew", pady=3)

        ttk.Label(right, text="Validation / errors", font=("Segoe UI", 11, "bold")).grid(row=2, column=0, sticky="w")
        self.validation_text = tk.Text(right, height=10, wrap="word", state="disabled")
        self.validation_text.grid(row=3, column=0, sticky="nsew", pady=(6, 0))

    def _build_sim_tab(self) -> None:
        f = self.tab_sim
        f.rowconfigure(2, weight=1)
        f.columnconfigure(0, weight=1)

        top = ttk.Frame(f)
        top.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))
        top.columnconfigure(8, weight=1)

        ttk.Label(top, text="Input w:").grid(row=0, column=0, sticky="w")
        self.input_entry = ttk.Entry(top, width=42)
        self.input_entry.grid(row=0, column=1, sticky="w", padx=6)
        ttk.Label(top, text="Max steps:").grid(row=0, column=2, sticky="w", padx=(14, 0))
        self.max_steps = ttk.Entry(top, width=10)
        self.max_steps.insert(0, "200000")
        self.max_steps.grid(row=0, column=3, sticky="w", padx=6)
        ttk.Label(top, text="Max stack:").grid(row=0, column=4, sticky="w", padx=(14, 0))
        self.max_stack = ttk.Entry(top, width=10)
        self.max_stack.insert(0, "200")
        self.max_stack.grid(row=0, column=5, sticky="w", padx=6)
        ttk.Button(top, text="Run (F5)", command=self._run_sim).grid(row=0, column=6, padx=(10, 0))
        ttk.Button(top, text="Clear", command=self._clear_trace).grid(row=0, column=7, padx=6)

        self.sim_status = ttk.Label(f, text="Load/validate a PDA, enter w, then run.", anchor="w")
        self.sim_status.grid(row=1, column=0, sticky="ew", padx=10)

        paned = ttk.Panedwindow(f, orient="horizontal")
        paned.grid(row=2, column=0, sticky="nsew", padx=10, pady=(6, 10))

        left = ttk.Frame(paned)
        right = ttk.Frame(paned, width=360)
        paned.add(left, weight=4)
        paned.add(right, weight=1)

        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)
        ttk.Label(left, text="Computation trace (accepting path)", font=("Segoe UI", 11, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )

        cols = ("step", "transition", "state", "remaining", "stack")
        self.trace_tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        self.trace_tree.heading("step", text="#")
        self.trace_tree.heading("transition", text="Transition")
        self.trace_tree.heading("state", text="State")
        self.trace_tree.heading("remaining", text="Remaining input")
        self.trace_tree.heading("stack", text="Stack (bottom … top)")
        self.trace_tree.column("step", width=50, stretch=False, anchor="e")
        self.trace_tree.column("transition", width=360, stretch=True)
        self.trace_tree.column("state", width=110, stretch=False)
        self.trace_tree.column("remaining", width=220, stretch=True)
        self.trace_tree.column("stack", width=260, stretch=True)
        self.trace_tree.grid(row=1, column=0, sticky="nsew")
        self.trace_tree.bind("<<TreeviewSelect>>", self._on_trace_select)

        y1 = ttk.Scrollbar(left, command=self.trace_tree.yview)
        y1.grid(row=1, column=1, sticky="ns")
        self.trace_tree.configure(yscrollcommand=y1.set)

        right.rowconfigure(3, weight=1)
        right.columnconfigure(0, weight=1)

        ttk.Label(right, text="Selected step", font=("Segoe UI", 11, "bold")).grid(row=0, column=0, sticky="w")
        self.step_detail = tk.Text(right, height=8, wrap="word", state="disabled")
        self.step_detail.grid(row=1, column=0, sticky="ew", pady=(6, 12))

        ttk.Label(right, text="PDA summary", font=("Segoe UI", 11, "bold")).grid(row=2, column=0, sticky="w")
        self.pda_summary = tk.Text(right, wrap="word", state="disabled")
        self.pda_summary.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        y2 = ttk.Scrollbar(right, command=self.pda_summary.yview)
        y2.grid(row=3, column=1, sticky="ns")
        self.pda_summary.configure(yscrollcommand=y2.set)

    def _build_cfg_tab(self) -> None:
        f = self.tab_cfg
        f.rowconfigure(1, weight=1)
        f.columnconfigure(0, weight=1)

        top = ttk.Frame(f)
        top.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        top.columnconfigure(4, weight=1)
        ttk.Button(top, text="Generate CFG (F6)", command=self._gen_cfg).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(top, text="Copy", command=self._copy_cfg).grid(row=0, column=1, padx=(0, 8))
        ttk.Button(top, text="Clear", command=self._clear_cfg).grid(row=0, column=2, padx=(0, 8))
        self.cfg_hint = ttk.Label(top, text="Conversion output appears below.", anchor="w")
        self.cfg_hint.grid(row=0, column=4, sticky="ew")

        self.cfg_text = tk.Text(f, wrap="none", undo=True)
        self.cfg_text.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        y = ttk.Scrollbar(f, command=self.cfg_text.yview)
        y.grid(row=1, column=1, sticky="ns", pady=(0, 10))
        self.cfg_text.configure(yscrollcommand=y.set)

    def _load_example_on_start(self) -> None:
        try:
            self._load_example("examples/anbn.json")
        except Exception:
            pass

    def _get_definition_text(self) -> str:
        return self.def_text.get("1.0", "end").strip()

    def _set_definition_text(self, s: str) -> None:
        self.def_text.delete("1.0", "end")
        self.def_text.insert("1.0", s)
        self._set_json_dirty(False)

    def _parse_pda(self):
        raw = self._get_definition_text()
        if not raw:
            raise PDAFormatError("Definition text is empty.")
        d = json.loads(raw)
        return pda_from_dict(d)

    def _validate(self) -> None:
        try:
            pda = self._parse_pda()
        except (json.JSONDecodeError, PDAFormatError) as e:
            self._pda_cache = None
            self._set_validation_text(str(e), ok=False)
            self._set_status("Invalid PDA definition.")
            return
        self._pda_cache = pda
        self._update_pda_summary()
        self._set_validation_text("Definition parsed and validated successfully.", ok=True)
        self._set_status("PDA validated.")

    def _pretty_print(self) -> None:
        try:
            d = json.loads(self._get_definition_text() or "{}")
        except json.JSONDecodeError as e:
            self._set_validation_text(str(e), ok=False)
            self._set_status("JSON error.")
            return
        self._set_definition_text(json.dumps(d, indent=2, sort_keys=True))
        self._set_status("JSON formatted.")

    def _load_json(self) -> None:
        path = filedialog.askopenfilename(
            title="Open PDA JSON",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                self._set_definition_text(f.read())
        except OSError as e:
            messagebox.showerror("File Error", str(e))
            return
        self._pda_cache = None
        self.sim_status.configure(text=f"Loaded: {path}. Click Validate.")
        self._set_validation_text(f"Loaded: {path}\nClick Validate to parse.", ok=True)
        self._set_status(f"Loaded {path}")

    def _save_json(self) -> None:
        # Validate first; then save normalized output
        try:
            pda = self._parse_pda()
        except (json.JSONDecodeError, PDAFormatError) as e:
            messagebox.showerror("Invalid PDA", str(e))
            return
        path = filedialog.asksaveasfilename(
            title="Save PDA JSON",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(pda_to_dict(pda), f, indent=2, sort_keys=True)
        except OSError as e:
            messagebox.showerror("File Error", str(e))
            return
        self.sim_status.configure(text=f"Saved: {path}")
        self._set_json_dirty(False)
        self._set_status(f"Saved {path}")

    def _load_example(self, rel_path: str) -> None:
        try:
            with open(rel_path, "r", encoding="utf-8") as f:
                self._set_definition_text(f.read())
        except OSError as e:
            messagebox.showerror("Example Error", str(e))
            return
        self._pda_cache = None
        self.sim_status.configure(text=f"Loaded example: {rel_path}. Click Validate, then Simulate.")
        self._set_validation_text(f"Loaded example: {rel_path}\nClick Validate, then Simulate (F5).", ok=True)
        self._set_status(f"Loaded example {rel_path}")

    def _run_sim(self) -> None:
        try:
            pda = self._pda_cache or self._parse_pda()
            self._pda_cache = pda
        except (json.JSONDecodeError, PDAFormatError) as e:
            self._set_validation_text(str(e), ok=False)
            self._set_status("Invalid PDA definition.")
            return

        w = self.input_entry.get()
        try:
            max_steps = int(self.max_steps.get())
            max_stack = int(self.max_stack.get())
        except ValueError:
            self._set_status("Invalid limits.")
            messagebox.showerror("Invalid limits", "Max steps and max stack must be integers.")
            return

        self._clear_trace()
        self.sim_status.configure(text="Running…")
        self._set_status("Simulation running…")
        self.update_idletasks()

        res = simulate(pda, w, max_steps=max_steps, max_stack=max_stack)
        status = "ACCEPTED" if res.accepted else "REJECTED"
        self.sim_status.configure(
            text=f"{status}  | explored={res.explored}  | max_frontier={res.max_frontier}  | path_len={len(res.accepting_path)}"
        )
        self._set_status(f"Simulation {status.lower()}.")

        if res.accepted:
            self._populate_trace_tree(res.accepting_path, w)
        else:
            self._populate_trace_tree((), w, message="No accepting computation found within limits.")

        self._update_pda_summary()

    def _gen_cfg(self) -> None:
        try:
            pda = self._pda_cache or self._parse_pda()
            self._pda_cache = pda
        except (json.JSONDecodeError, PDAFormatError) as e:
            self._set_validation_text(str(e), ok=False)
            self._set_status("Invalid PDA definition.")
            return
        try:
            cfg = pda_to_cfg_sipser(pda)
            out = format_cfg(cfg)
        except Exception as e:
            messagebox.showerror("Conversion error", str(e))
            return
        self.cfg_text.delete("1.0", "end")
        self.cfg_text.insert("1.0", out)
        self._last_cfg_text = out
        self._set_status("CFG generated.")

    def _copy_cfg(self) -> None:
        s = self.cfg_text.get("1.0", "end").strip()
        if not s:
            return
        self.clipboard_clear()
        self.clipboard_append(s)
        self._set_status("CFG copied to clipboard.")

    def _clear_cfg(self) -> None:
        self.cfg_text.delete("1.0", "end")
        self._last_cfg_text = ""
        self._set_status("CFG cleared.")

    def _clear_trace(self) -> None:
        if hasattr(self, "trace_tree"):
            for item in self.trace_tree.get_children():
                self.trace_tree.delete(item)
        if hasattr(self, "step_detail"):
            self.step_detail.configure(state="normal")
            self.step_detail.delete("1.0", "end")
            self.step_detail.configure(state="disabled")

    def _update_pda_summary(self) -> None:
        try:
            pda = self._pda_cache
            if pda is None:
                pda = self._parse_pda()
                self._pda_cache = pda
        except Exception:
            return

        lines = []
        lines.append(f"States: {len(pda.states)}")
        lines.append(f"Σ (input alphabet): {sorted(pda.input_alphabet)}")
        lines.append(f"Γ (stack alphabet): {sorted(pda.stack_alphabet)}")
        lines.append(f"Start state: {pda.start_state}")
        lines.append(f"Accept states: {sorted(pda.accept_states)}")
        lines.append(f"Start stack symbol: {pda.start_stack_symbol}")
        lines.append(
            "Acceptance: "
            + f"empty_input={pda.acceptance.require_empty_input}, "
            + f"final_state={pda.acceptance.accept_by_final_state}, "
            + f"empty_stack={pda.acceptance.require_empty_stack}"
        )
        lines.append(f"Transitions: {len(pda.transitions)}")

        self.pda_summary.configure(state="normal")
        self.pda_summary.delete("1.0", "end")
        self.pda_summary.insert("1.0", "\n".join(lines))
        self.pda_summary.configure(state="disabled")

    def _populate_trace_tree(self, path: tuple[Step, ...], w: str, *, message: str | None = None) -> None:
        for item in self.trace_tree.get_children():
            self.trace_tree.delete(item)

        if message:
            self.trace_tree.insert("", "end", values=("", message, "", "", ""))
            return

        for i, step in enumerate(path):
            c = step.config
            remaining = w[c.input_index :]
            stack_s = " ".join(c.stack)
            if step.transition is None:
                trans_s = "INIT"
            else:
                t = step.transition
                a = t.input_symbol if t.input_symbol != "" else "ε"
                pop = t.pop_symbol if t.pop_symbol != "" else "ε"
                push = "".join(t.push_symbols) if t.push_symbols else "ε"
                trans_s = f"({t.from_state}, {a}, {pop})→({t.to_state}, {push})"
            self.trace_tree.insert("", "end", iid=str(i), values=(i, trans_s, c.state, remaining, stack_s))

        if path:
            self.trace_tree.selection_set("0")
            self.trace_tree.focus("0")

    def _on_trace_select(self, _e=None) -> None:
        sel = self.trace_tree.selection()
        if not sel:
            return
        iid = sel[0]
        try:
            idx = int(iid)
        except ValueError:
            return
        w = self.input_entry.get()
        # Rebuild details from the formatted string (high-signal, consistent output).
        # This keeps the detail panel stable even if columns change.
        # We fetch the row and display it plus the verbose formatter.
        values = self.trace_tree.item(iid, "values")
        detail_lines = []
        detail_lines.append(f"Step {values[0]}")
        detail_lines.append(f"Transition: {values[1]}")
        detail_lines.append(f"State: {values[2]}")
        detail_lines.append(f"Remaining input: '{values[3]}'")
        detail_lines.append(f"Stack: {values[4]}")
        self.step_detail.configure(state="normal")
        self.step_detail.delete("1.0", "end")
        self.step_detail.insert("1.0", "\n".join(detail_lines))
        self.step_detail.configure(state="disabled")

    def _set_validation_text(self, text: str, *, ok: bool) -> None:
        if not hasattr(self, "validation_text"):
            return
        self.validation_text.configure(state="normal")
        self.validation_text.delete("1.0", "end")
        prefix = "OK\n\n" if ok else "ERROR\n\n"
        self.validation_text.insert("1.0", prefix + text)
        self.validation_text.configure(state="disabled")

    def _set_status(self, text: str) -> None:
        if hasattr(self, "status"):
            self.status.configure(text=text)

    def _on_json_modified(self, _e=None) -> None:
        # Clear Tk's modified flag to avoid repeated events.
        try:
            self.def_text.edit_modified(False)
        except Exception:
            return
        self._set_json_dirty(True)

    def _set_json_dirty(self, dirty: bool) -> None:
        if not hasattr(self, "json_dirty"):
            return
        self.json_dirty.configure(text="Unsaved edits" if dirty else "")

    def _about(self) -> None:
        messagebox.showinfo(
            "About",
            "PDA Constructor & Simulator\n\n"
            "Features:\n"
            "- JSON PDA definitions\n"
            "- Nondeterministic simulation with epsilon transitions\n"
            "- PDA → CFG conversion (Sipser-style)\n",
        )


def main() -> None:
    App().mainloop()


if __name__ == "__main__":
    main()

