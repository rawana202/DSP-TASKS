import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


# ---------------------------------------------------------------------------
# 1) Reading signal files
# ---------------------------------------------------------------------------
# Two kinds of files are used in this task:
#   a) Normal signal files: 3 header lines (type, periodic, N) then "index value" lines.
#   b) Class / test files (point 3): just one number per line, no header, no index.

def read_signal(path):
    lines = [line.strip() for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
             if line.strip()]
    # Case a) the file has a header: line 3 is N and N lines with two numbers follow.
    try:
        count = int(lines[2])
        if len(lines) == 3 + count and all(len(line.split()) == 2 for line in lines[3:]):
            indices = [int(float(line.split()[0])) for line in lines[3:]]
            samples = [float(line.split()[1]) for line in lines[3:]]
            return indices, samples
    except (ValueError, IndexError):
        pass
    # Case b) one number per line: the index is just its position 0, 1, 2, ...
    try:
        samples = [float(line) for line in lines]
    except ValueError:
        raise ValueError("Invalid signal file. Expected a header with index/value pairs, "
                         "or one number per line.")
    if not samples:
        raise ValueError("The signal file is empty.")
    return list(range(len(samples))), samples


#Direct (circular) normalized cross correlation

def correlate(signal1, signal2):
    N = len(signal1)
    if N == 0 or len(signal2) != N:
        raise ValueError("The two signals must have the same number of samples.")

    # The normalization value (it is the same for every j).
    energy1 = sum(value * value for value in signal1)
    energy2 = sum(value * value for value in signal2)
    normalizer = math.sqrt(energy1 * energy2) / N
    if normalizer == 0:
        raise ValueError("A signal with all zeros cannot be correlated.")

    result = []
    for j in range(N):
        total = 0
        for n in range(N):
            total += signal1[n] * signal2[(n + j) % N]
        r = total / N 
        result.append(r / normalizer)
    return result


# 3) Time delay with correlation
# The shift j where the correlation is the biggest (in absolute value) is the
# number of samples one signal is delayed from the other.
# Delay in seconds = j / Fs  (each sample takes 1/Fs seconds).

def time_delay(signal1, signal2, sampling_frequency):
    if sampling_frequency <= 0:
        raise ValueError("Sampling frequency must be a positive number.")
    correlation = correlate(signal1, signal2)
    best_lag = 0
    for j in range(len(correlation)):
        if abs(correlation[j]) > abs(correlation[best_lag]):
            best_lag = j
    return best_lag, best_lag / sampling_frequency, correlation


# ---------------------------------------------------------------------------
# 4) Classification (template matching)
# ---------------------------------------------------------------------------
# For each class:
#   - correlate the test signal with every template of that class,
#   - keep the MAX correlation value of each template,
#   - take the AVERAGE of those max values.
# The test signal belongs to the class with the bigger average.

def remove_mean(samples):
    # The EOG signals all sit around ~130. That constant level is the same in
    # every file, so it makes every correlation ~0.999 and hides the real shape.
    # Subtracting the average keeps only the shape (the up/down movement).
    average = sum(samples) / len(samples)
    return [value - average for value in samples]


def class_score(test_samples, templates):
    max_values = [max(correlate(test_samples, template)) for template in templates]
    return sum(max_values) / len(max_values)


def classify(test_samples, class_a_templates, class_b_templates):
    if not class_a_templates or not class_b_templates:
        raise ValueError("Load the templates of both classes first.")
    test_samples = remove_mean(test_samples)
    class_a_templates = [remove_mean(template) for template in class_a_templates]
    class_b_templates = [remove_mean(template) for template in class_b_templates]
    score_a = class_score(test_samples, class_a_templates)
    score_b = class_score(test_samples, class_b_templates)
    winner = "Class A" if score_a >= score_b else "Class B"
    return winner, score_a, score_b


# ---------------------------------------------------------------------------
# 5) The GUI page
# ---------------------------------------------------------------------------

def create_page(parent):
    # Imported here so the calculation functions also work without a GUI backend.
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure

    page = ttk.Frame(parent)
    signals = [None, None]                  # (indices, samples) of signal 1 and 2
    classes = {"A": [], "B": []}            # list of templates (samples) per class
    test_signal = [None]                    # samples of the signal to classify
    sampling_frequency = tk.StringVar(value="")
    status = tk.StringVar(value="Load two signals to correlate, or load class templates to classify.")

    ttk.Label(page, text="Task 6 — Correlation", font=("Segoe UI", 16, "bold")).pack(pady=8)

    # Row 1: correlation and time delay
    row1 = ttk.Frame(page)
    row1.pack(fill="x", padx=10, pady=2)
    # Row 2: classification
    row2 = ttk.Frame(page)
    row2.pack(fill="x", padx=10, pady=2)

    figure = Figure(figsize=(6, 4), constrained_layout=True)
    top_axes, bottom_axes = figure.subplots(2, 1)
    canvas = FigureCanvasTkAgg(figure, master=page)
    canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=6)

    table_frame = ttk.Frame(page)
    table_frame.pack(fill="x", padx=10, pady=5)
    table = ttk.Treeview(table_frame, columns=("j", "r"), show="headings", height=5)
    scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="x", expand=True)
    ttk.Label(page, textvariable=status, wraplength=700).pack(fill="x", padx=10, pady=5)

    def set_table(names, rows):
        table.configure(columns=names, displaycolumns=names)
        for name in names:
            table.heading(name, text=name)
            table.column(name, width=150, anchor="center")
        table.delete(*table.get_children())
        for row in rows:
            table.insert("", "end", values=row)

    def ask_file(title):
        return filedialog.askopenfilename(title=title, filetypes=[("Text files", "*.txt")])

    def load_signal(slot):
        path = ask_file(f"Choose signal {slot + 1}")
        if not path:
            return
        try:
            signals[slot] = read_signal(path)
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot load signal", str(error), parent=page)
            return
        signal_buttons[slot].configure(text=f"{slot + 1}: {Path(path).name}")
        status.set(f"Loaded {Path(path).name} ({len(signals[slot][1])} samples).")

    def draw_correlation(correlation, title, mark_lag=None):
        top_axes.clear()
        bottom_axes.clear()
        top_axes.set_title("Input signals")
        top_axes.stem(signals[0][0], signals[0][1], linefmt="C0-", markerfmt="C0o", label="Signal 1")
        top_axes.stem(signals[1][0], signals[1][1], linefmt="C1-", markerfmt="C1s", label="Signal 2")
        top_axes.legend()
        top_axes.grid(True)
        lags = list(range(len(correlation)))
        bottom_axes.set_title(title)
        bottom_axes.set_xlabel("Shift j (samples)")
        bottom_axes.set_ylabel("Normalized r12(j)")
        bottom_axes.stem(lags, correlation)
        if mark_lag is not None:
            bottom_axes.plot([mark_lag], [correlation[mark_lag]], "ro", markersize=10)
        bottom_axes.grid(True)
        canvas.draw_idle()
        set_table(("j", "r12(j)"), [(j, f"{value:.8f}") for j, value in enumerate(correlation)])

    def get_two_signals():
        if signals[0] is None or signals[1] is None:
            raise ValueError("Load Signal 1 and Signal 2 first.")
        return signals[0][1], signals[1][1]

    def run_correlation():
        try:
            correlation = correlate(*get_two_signals())
        except ValueError as error:
            messagebox.showerror("Check input", str(error), parent=page)
            return
        draw_correlation(correlation, "Normalized cross correlation")
        status.set(f"Correlation done: {len(correlation)} values.")

    def run_time_delay():
        try:
            text = sampling_frequency.get().strip()
            if not text:
                raise ValueError("Enter the sampling frequency (Hz) first.")
            fs = float(text)
            lag, delay, correlation = time_delay(*get_two_signals(), fs)
        except ValueError as error:
            messagebox.showerror("Check input", str(error), parent=page)
            return
        draw_correlation(correlation, "Correlation (red = max |r|)", mark_lag=lag)
        status.set(f"Max |correlation| at j = {lag} samples  ->  time delay = {lag}/{fs:g} = {delay:.6g} s")

    def load_class(name):
        paths = filedialog.askopenfilenames(title=f"Choose all templates of Class {name}",
                                            filetypes=[("Text files", "*.txt")])
        if not paths:
            return
        try:
            classes[name] = [read_signal(path)[1] for path in paths]
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot load templates", str(error), parent=page)
            return
        class_buttons[name].configure(text=f"Class {name}: {len(paths)} files")
        status.set(f"Loaded {len(paths)} templates for Class {name}.")

    def load_test():
        path = ask_file("Choose the test signal")
        if not path:
            return
        try:
            test_signal[0] = read_signal(path)[1]
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot load signal", str(error), parent=page)
            return
        test_button.configure(text=f"Test: {Path(path).name}")
        status.set(f"Loaded test signal {Path(path).name}.")

    def run_classify():
        try:
            if test_signal[0] is None:
                raise ValueError("Load the test signal first.")
            winner, score_a, score_b = classify(test_signal[0], classes["A"], classes["B"])
        except ValueError as error:
            messagebox.showerror("Check input", str(error), parent=page)
            return
        top_axes.clear()
        bottom_axes.clear()
        top_axes.set_title("Test signal")
        top_axes.plot(test_signal[0])
        top_axes.grid(True)
        bottom_axes.set_title("Average of max correlation per class")
        bottom_axes.bar(["Class A", "Class B"], [score_a, score_b], color=["C0", "C1"])
        bottom_axes.grid(True, axis="y")
        canvas.draw_idle()
        set_table(("Class", "Average max correlation"),
                  [("Class A", f"{score_a:.6f}"), ("Class B", f"{score_b:.6f}")])
        status.set(f"The test signal belongs to {winner}.")

    signal_buttons = []
    for slot in range(2):
        button = ttk.Button(row1, text=f"Load Signal {slot + 1}",
                            command=lambda index=slot: load_signal(index))
        button.pack(side="left", padx=4)
        signal_buttons.append(button)
    ttk.Button(row1, text="Correlate", command=run_correlation).pack(side="left", padx=4)
    ttk.Label(row1, text="Fs (Hz)").pack(side="left", padx=(8, 2))
    ttk.Entry(row1, textvariable=sampling_frequency, width=7).pack(side="left", padx=2)
    ttk.Button(row1, text="Time Delay", command=run_time_delay).pack(side="left", padx=4)

    class_buttons = {}
    for name in ("A", "B"):
        button = ttk.Button(row2, text=f"Load Class {name}", command=lambda n=name: load_class(n))
        button.pack(side="left", padx=4)
        class_buttons[name] = button
    test_button = ttk.Button(row2, text="Load Test Signal", command=load_test)
    test_button.pack(side="left", padx=4)
    ttk.Button(row2, text="Classify", command=run_classify).pack(side="left", padx=4)
    ttk.Button(row2, text="Run Tests", command=lambda: run_tests()).pack(side="left", padx=4)

    def run_tests():
        import importlib.util
        test_path = Path(__file__).resolve().parent / "task6" / "test_task6.py"
        try:
            spec = importlib.util.spec_from_file_location("test_task6", test_path)
            tests = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(tests)
            results = tests.run_all_tests()
        except Exception as error:
            messagebox.showerror("Cannot run tests", str(error), parent=page)
            return
        lines = [f"{name}: {result}" for name, result in results]
        messagebox.showinfo("Test results", "\n".join(lines), parent=page)
        status.set(" | ".join(lines))

    bottom_axes.axis("on")
    return page
