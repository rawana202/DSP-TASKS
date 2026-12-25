import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


# ---------------------------------------------------------------------------
# 1) Reading & writing signal files (same format as task 5)
# ---------------------------------------------------------------------------

def parse_number(text):
    return float(text.strip().rstrip("fF"))


def read_signal_file(path):
    lines = [
        line.strip()
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    for header in (3, 1):
        try:
            count = int(lines[header - 1])
            if count <= 0 or len(lines) != header + count:
                continue
            kind = "frequency" if header == 3 and lines[0] == "1" else "time"
            first_column, second_column = [], []
            for line in lines[header:]:
                left, right = line.replace(",", " ").split()
                first_column.append(parse_number(left))
                second_column.append(parse_number(right))
            values = first_column + second_column
            if not all(math.isfinite(value) for value in values):
                raise ValueError()
            return kind, first_column, second_column
        except (ValueError, IndexError):
            continue
    raise ValueError(
        "Invalid signal file. Expected a header (type, periodic, N) and N lines of pairs."
    )


def write_signal_file(path, first_column, second_column):
    lines = ["0", "0", str(len(first_column))]
    for left, right in zip(first_column, second_column):
        lines.append(f"{int(left)} {right:.15g}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 2) Your FIR Filter logic (from FIR.py)
# ---------------------------------------------------------------------------

def convolve(first_indices, first_samples, second_indices, second_samples):
    output = {}
    for first_index, first_sample in zip(first_indices, first_samples):
        for second_index, second_sample in zip(second_indices, second_samples):
            output_index = first_index + second_index
            output[output_index] = (
                output.get(output_index, 0.0) + first_sample * second_sample
            )
    output_indices = sorted(output)
    return output_indices, [output[index] for index in output_indices]


def fourier_transform(values, inverse=False):
    N = len(values)
    if N == 0:
        raise ValueError("The signal is empty.")
    sign = 1 if inverse else -1

    result = []
    for k in range(N):
        total = 0
        for n in range(N):
            angle = sign * 2 * math.pi * ((k * n) % N) / N
            total += values[n] * complex(math.cos(angle), math.sin(angle))
        if inverse:
            total = total / N
        result.append(total)
    return result


def filter(filter_type, fs, fc1, fc2, stopatt, tr_band):
    winval = [21, 44, 53, 75]
    Nval = [0.9, 3.1, 3.3, 5.5]
    upd1 = [tr_band / 2, -tr_band / 2, -tr_band / 2, tr_band / 2]
    upd2 = [0, 0, tr_band / 2, -tr_band / 2]
    types = ["low", "high", "bandpass", "bandstop"]
    idx1 = types.index(filter_type)

    fc1 = (fc1 + upd1[idx1]) / fs
    fc2 = (fc2 + upd2[idx1]) / fs

    f1 = [
        lambda k: 2 * fc1 if k == 0 else math.sin(2 * math.pi * fc1 * k) / (math.pi * k),
        lambda k: 1 - 2 * fc1 if k == 0 else -math.sin(2 * math.pi * fc1 * k) / (math.pi * k),
        lambda k: 2 * (fc2 - fc1) if k == 0 else (math.sin(2 * math.pi * fc2 * k) - math.sin(2 * math.pi * fc1 * k)) / (math.pi * k),
        lambda k: 1 - 2 * (fc2 - fc1) if k == 0 else (math.sin(2 * math.pi * fc1 * k) - math.sin(2 * math.pi * fc2 * k)) / (math.pi * k),
    ]

    idx2 = 0
    while idx2 < 3 and stopatt > winval[idx2]:
        idx2 += 1

    N = int(math.ceil(Nval[idx2] / (tr_band / fs)))
    N += (N % 2 == 0)

    f2 = [
        lambda k: 1,
        lambda k: 0.5 + 0.5 * math.cos(2 * math.pi * k / N),
        lambda k: 0.54 + 0.46 * math.cos(2 * math.pi * k / N),
        lambda k: 0.42 + 0.5 * math.cos(2 * math.pi * k / (N - 1)) + 0.08 * math.cos(4 * math.pi * k / (N - 1)),
    ]

    M = (N - 1) // 2
    h = [f1[idx1](n - M) * f2[idx2](n - M) for n in range(N)]

    indices = list(range(-M, M + 1))
    return indices, h


def fir1(first_indices, first_samples, filter_type, fs, fc1, fc2, stopatt, tr_band):
    second_indices, second_samples = filter(filter_type, fs, fc1, fc2, stopatt, tr_band)
    return convolve(first_indices, first_samples, second_indices, second_samples)


def fir2(first_indices, first_samples, filter_type, fs, fc1, fc2, stopatt, tr_band):
    second_indices, second_samples = filter(filter_type, fs, fc1, fc2, stopatt, tr_band)
    out_len = len(first_samples) + len(second_samples) - 1
    padded_first = list(first_samples) + [0.0] * (out_len - len(first_samples))
    padded_second = list(second_samples) + [0.0] * (out_len - len(second_samples))
    fft1 = fourier_transform(padded_first)
    fft2 = fourier_transform(padded_second)
    fft_product = [a * b for a, b in zip(fft1, fft2)]
    out_samples = [x.real for x in fourier_transform(fft_product, inverse=True)]
    start_idx = first_indices[0] + second_indices[0]
    output_indices = list(range(start_idx, start_idx + out_len))
    return output_indices, out_samples


# ---------------------------------------------------------------------------
# 3) The GUI page (matches task 5 style)
# ---------------------------------------------------------------------------

def create_page(parent):
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg  # pyright: ignore[reportMissingModuleSource]
    from matplotlib.figure import Figure  # pyright: ignore[reportMissingModuleSource]

    page = ttk.Frame(parent)
    state = {
        "time": None,      # (indices, samples) of loaded input signal
        "result": None,    # (indices, samples) ready to save
    }

    filter_type_var = tk.StringVar(value="low")
    method_var = tk.StringVar(value="fir1")
    fs_var = tk.StringVar(value="8000")
    fc1_var = tk.StringVar(value="1500")
    fc2_var = tk.StringVar(value="2500")
    stopatt_var = tk.StringVar(value="50")
    tr_band_var = tk.StringVar(value="500")
    status = tk.StringVar(value="Load a time-domain signal, set filter specs, and click Apply Filter.")

    ttk.Label(page, text="Task 6 — FIR Filter Design & Application", font=("Segoe UI", 16, "bold")).pack(
        pady=8
    )

    # Row 1: File & action buttons
    controls = ttk.Frame(page)
    controls.pack(fill="x", padx=10, pady=2)

    # Row 2: Filter specifications
    specs = ttk.Frame(page)
    specs.pack(fill="x", padx=10, pady=4)

    ttk.Label(specs, text="Type:").pack(side="left", padx=(2, 2))
    ttk.Combobox(
        specs, textvariable=filter_type_var, values=("low", "high", "bandpass", "bandstop"),
        state="readonly", width=10
    ).pack(side="left", padx=2)

    ttk.Label(specs, text="Method:").pack(side="left", padx=(8, 2))
    ttk.Combobox(
        specs, textvariable=method_var, values=("fir1", "fir2"),
        state="readonly", width=6
    ).pack(side="left", padx=2)

    for label, var, width in (
        ("Fs:", fs_var, 7),
        ("fc1:", fc1_var, 7),
        ("fc2:", fc2_var, 7),
        ("StopAtt:", stopatt_var, 5),
        ("TransBand:", tr_band_var, 6),
    ):
        ttk.Label(specs, text=label).pack(side="left", padx=(8, 2))
        ttk.Entry(specs, textvariable=var, width=width).pack(side="left", padx=2)

    # Plots
    figure = Figure(figsize=(6, 4), constrained_layout=True)
    top_axes, bottom_axes = figure.subplots(2, 1)
    canvas = FigureCanvasTkAgg(figure, master=page)
    canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=6)

    # Table
    table_frame = ttk.Frame(page)
    table_frame.pack(fill="x", padx=10, pady=5)
    columns = ("n", "Value")
    table = ttk.Treeview(table_frame, columns=columns, show="headings", height=6)
    for col in columns:
        table.heading(col, text=col)
        table.column(col, width=120, anchor="center")
    scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="x", expand=True)

    ttk.Label(page, textvariable=status, wraplength=700).pack(fill="x", padx=10, pady=5)

    def show_table(headers, indices, values):
        table.configure(columns=headers, displaycolumns=headers)
        for h in headers:
            table.heading(h, text=h)
            table.column(h, width=120, anchor="center")
        table.delete(*table.get_children())
        for idx, val in zip(indices, values):
            table.insert("", "end", values=(int(idx), f"{val:.8g}"))

    def parse_params():
        ftype = filter_type_var.get()
        fs = float(fs_var.get().strip())
        fc1 = float(fc1_var.get().strip())
        fc2 = float(fc2_var.get().strip())
        stopatt = float(stopatt_var.get().strip())
        tr_band = float(tr_band_var.get().strip())
        if fs <= 0 or tr_band <= 0:
            raise ValueError("Fs and Transition Band must be positive numbers.")
        return ftype, fs, fc1, fc2, stopatt, tr_band

    def load_signal():
        path = filedialog.askopenfilename(title="Choose signal", filetypes=[("Text files", "*.txt")])
        if not path:
            return
        try:
            kind, first_col, second_col = read_signal_file(path)
            if kind != "time":
                raise ValueError("Please load a time-domain signal file (type 0).")
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot load signal", str(error), parent=page)
            return

        indices = [int(round(v)) for v in first_col]
        state["time"] = (indices, second_col)
        state["result"] = None

        top_axes.clear()
        bottom_axes.clear()
        top_axes.set_title(f"Input Signal: {Path(path).name}")
        top_axes.set_xlabel("Sample index (n)")
        top_axes.set_ylabel("Amplitude")
        top_axes.stem(indices, second_col)
        top_axes.grid(True)
        bottom_axes.axis("off")
        canvas.draw_idle()

        show_table(("n", "x(n)"), indices, second_col)
        status.set(f"Loaded {len(second_col)} samples from {Path(path).name}. Click Apply Filter.")

    def design_only():
        try:
            ftype, fs, fc1, fc2, stopatt, tr_band = parse_params()
            h_idx, h_val = filter(ftype, fs, fc1, fc2, stopatt, tr_band)
        except Exception as error:
            messagebox.showerror("Check input", str(error), parent=page)
            return

        state["result"] = (list(h_idx), list(h_val))
        top_axes.clear()
        bottom_axes.clear()
        top_axes.set_title(f"Filter Impulse Response h(n) — {ftype} (N={len(h_val)})")
        top_axes.set_xlabel("n")
        top_axes.set_ylabel("h(n)")
        top_axes.stem(h_idx, h_val)
        top_axes.grid(True)
        bottom_axes.axis("off")
        canvas.draw_idle()

        show_table(("n", "h(n)"), h_idx, h_val)
        status.set(f"Filter designed: {ftype}, N = {len(h_val)} coefficients.")

    def apply_filter():
        if state["time"] is None:
            messagebox.showerror("Check input", "Load a time-domain signal first.", parent=page)
            return
        try:
            ftype, fs, fc1, fc2, stopatt, tr_band = parse_params()
            in_idx, in_val = state["time"]
            if method_var.get() == "fir1":
                out_idx, out_val = fir1(in_idx, in_val, ftype, fs, fc1, fc2, stopatt, tr_band)
            else:
                out_idx, out_val = fir2(in_idx, in_val, ftype, fs, fc1, fc2, stopatt, tr_band)
        except Exception as error:
            messagebox.showerror("Error", str(error), parent=page)
            return

        state["result"] = (out_idx, out_val)

        top_axes.clear()
        bottom_axes.clear()
        bottom_axes.axis("on")

        top_axes.set_title("Input Signal x(n)")
        top_axes.set_ylabel("Amplitude")
        top_axes.stem(in_idx, in_val)
        top_axes.grid(True)

        bottom_axes.set_title(f"Filtered Output y(n) — {ftype} ({method_var.get()})")
        bottom_axes.set_xlabel("Sample index (n)")
        bottom_axes.set_ylabel("Amplitude")
        bottom_axes.stem(out_idx, out_val, linefmt="C1-", markerfmt="C1o")
        bottom_axes.grid(True)
        canvas.draw_idle()

        show_table(("n", "y(n)"), out_idx, out_val)
        status.set(
            f"Filtered with {method_var.get()} ({ftype}): {len(out_val)} output samples "
            f"(indices {out_idx[0]} to {out_idx[-1]})."
        )

    def save_result():
        if state["result"] is None:
            messagebox.showerror("Nothing to save", "Design or apply a filter first.", parent=page)
            return
        path = filedialog.asksaveasfilename(
            title="Save result", defaultextension=".txt", filetypes=[("Text files", "*.txt")]
        )
        if not path:
            return
        try:
            write_signal_file(path, *state["result"])
        except OSError as error:
            messagebox.showerror("Cannot save", str(error), parent=page)
            return
        status.set(f"Saved to {Path(path).name}.")

    def run_tests():
        import importlib.util

        test_path = Path(__file__).resolve().parent / "task7" / "test_task7.py"
        try:
            spec = importlib.util.spec_from_file_location("test_task7", test_path)
            tests = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(tests)
            results = tests.run_all_tests()
        except Exception as error:
            messagebox.showerror("Cannot run tests", str(error), parent=page)
            return
        lines = [f"{name}: {'PASSED' if passed else 'FAILED'}" for name, passed in results]
        if all(passed for _, passed in results):
            messagebox.showinfo("Test results", "\n".join(lines), parent=page)
        else:
            messagebox.showwarning("Test results", "\n".join(lines), parent=page)
        status.set(" | ".join(lines))

    ttk.Button(controls, text="Load Signal", command=load_signal).pack(side="left", padx=4)
    ttk.Button(controls, text="Design Filter h(n)", command=design_only).pack(side="left", padx=4)
    ttk.Button(controls, text="Apply Filter", command=apply_filter).pack(side="left", padx=4)
    ttk.Button(controls, text="Save Result", command=save_result).pack(side="left", padx=4)
    ttk.Button(controls, text="Run Tests", command=run_tests).pack(side="left", padx=4)

    bottom_axes.axis("off")
    return page
