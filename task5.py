import cmath
import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


# ---------------------------------------------------------------------------
# 1) Reading signal files
# ---------------------------------------------------------------------------
# A file has 3 header lines and then N data lines:
#   line 1: signal type -> 0 = time domain, 1 = frequency domain
#   line 2: is periodic -> 0 or 1 (we do not need it here)
#   line 3: N           -> how many data lines follow
# Time domain lines are      "index value"       e.g. "0 1"
# Frequency domain lines are "amplitude phase"   e.g. "64 1.5708"
# Files with only one header line (just N) are treated as time domain.

def parse_number(text):
    # Some course files write numbers like "20.905f" (C# style), so remove the "f".
    return float(text.strip().rstrip("fF"))


def read_signal_file(path):
    # Read all non-empty lines and remove spaces at both ends.
    lines = [
        line.strip()
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    # Try the 3-line header first, then the 1-line header (same idea as task 3).
    for header in (3, 1):
        try:
            count = int(lines[header - 1])               # N is the last header line
            if count <= 0 or len(lines) != header + count:
                continue                                 # wrong header size, try the next one
            kind = "frequency" if header == 3 and lines[0] == "1" else "time"
            first_column, second_column = [], []
            for line in lines[header:]:
                left, right = line.replace(",", " ").split()   # allow "a,b" or "a b"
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


def write_signal_file(path, kind, first_column, second_column):
    # Save in the same format we read: type, periodic(0), N, then the pairs.
    signal_type = 1 if kind == "frequency" else 0
    lines = [str(signal_type), "0", str(len(first_column))]
    for left, right in zip(first_column, second_column):
        if kind == "time":
            lines.append(f"{int(left)} {right:.15g}")    # index is a whole number
        else:
            lines.append(f"{left:.15g} {right:.15g}")    # amplitude phase
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 2) One smart code for both DFT and IDFT (using the Fast Fourier Transform)
# ---------------------------------------------------------------------------
# DFT : X(k) = sum over n of x(n) * e^(-j 2 pi k n / N)
# IDFT: x(n) = (1/N) * sum over k of X(k) * e^(+j 2 pi k n / N)
# The only differences are the SIGN in the power (- or +) and dividing by N.
# So one function does both: inverse=False -> DFT, inverse=True -> IDFT.

def fourier_transform(values, inverse=False):
    values = [complex(value) for value in values]   # work with complex numbers
    if not values:
        raise ValueError("The signal is empty.")
    sign = 1 if inverse else -1                     # + for IDFT, - for DFT
    result = fast_fourier(values, sign)
    if inverse:
        count = len(values)
        result = [value / count for value in result]   # IDFT divides by N
    return result


def fast_fourier(values, sign):
    # FFT idea (divide and conquer): split the signal into the samples at even
    # positions and at odd positions, transform each half (smaller problem),
    # then join the two halves. Each level costs N steps and there are log2(N)
    # levels, so the total work is N log N instead of N * N.
    count = len(values)
    if count == 1:
        return values[:]                            # the transform of 1 sample is itself

    if count % 2 == 1:
        # Odd length cannot be split in two equal halves, so use the
        # direct formula for this piece (still correct, just slower).
        return [
            sum(
                values[n] * cmath.exp(sign * 2j * math.pi * k * n / count)
                for n in range(count)
            )
            for k in range(count)
        ]

    even_part = fast_fourier(values[0::2], sign)    # samples 0, 2, 4, ...
    odd_part = fast_fourier(values[1::2], sign)     # samples 1, 3, 5, ...
    half = count // 2
    result = [0j] * count
    for k in range(half):
        # "Twiddle factor": rotates the odd part by the right angle.
        twiddle = cmath.exp(sign * 2j * math.pi * k / count) * odd_part[k]
        result[k] = even_part[k] + twiddle          # first half of the output
        result[k + half] = even_part[k] - twiddle   # second half (same work reused)
    return result


# ---------------------------------------------------------------------------
# 3) Small helpers for amplitude / phase
# ---------------------------------------------------------------------------

def clean(value, tolerance=1e-9):
    # Computers leave tiny leftovers like 1e-15 instead of 0, so make them 0.
    return 0.0 if abs(value) < tolerance else value


def to_amplitude_phase(spectrum):
    amplitudes = [clean(abs(value)) for value in spectrum]          # |X(k)|
    phases = [
        0.0 if amplitude == 0 else clean(math.atan2(value.imag, value.real))
        for value, amplitude in zip(spectrum, amplitudes)
    ]                                                               # angle of X(k)
    return amplitudes, phases


def from_amplitude_phase(amplitudes, phases):
    # Build X(k) back from its length (amplitude) and angle (phase).
    return [cmath.rect(amplitude, phase) for amplitude, phase in zip(amplitudes, phases)]


def to_real_signal(signal, decimals=10):
    # After the IDFT the result should be real numbers, so keep the real part.
    # Rounding to 10 decimals removes computer leftovers like 0.9999999999999998
    # (so we get 1.0 exactly, which the course compare function needs).
    return [clean(round(value.real, decimals)) for value in signal]


def frequencies_in_hz(count, sampling_frequency):
    # Bin k sits at frequency k * Fs / N Hz.
    return [k * sampling_frequency / count for k in range(count)]


# ---------------------------------------------------------------------------
# 4) The GUI page
# ---------------------------------------------------------------------------

def create_page(parent):
    # Imported here so the calculation functions also work without a GUI backend.
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure

    page = ttk.Frame(parent)
    state = {
        "time": None,        # (indices, samples) of the loaded / reconstructed time signal
        "spectrum": None,    # list of complex X(k), from a DFT or a loaded frequency file
        "result": None,      # (kind, column 1, column 2) ready to be saved
    }
    sampling_frequency = tk.StringVar(value="")
    status = tk.StringVar(value="Load a time signal (for DFT) or a frequency signal (for IDFT).")

    ttk.Label(page, text="Task 5 — Fourier Transform (DFT / IDFT)", font=("Segoe UI", 16, "bold")).pack(
        pady=8
    )
    controls = ttk.Frame(page)
    controls.pack(fill="x", padx=10)

    figure = Figure(figsize=(6, 4), constrained_layout=True)
    top_axes, bottom_axes = figure.subplots(2, 1)
    canvas = FigureCanvasTkAgg(figure, master=page)
    canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=6)

    table_frame = ttk.Frame(page)
    table_frame.pack(fill="x", padx=10, pady=5)
    columns = ("k", "Frequency", "Amplitude", "Phase")
    table = ttk.Treeview(table_frame, columns=columns, show="headings", height=6)
    for column in columns:
        table.heading(column, text=column)
        table.column(column, width=110, anchor="center")
    scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="x", expand=True)
    ttk.Label(page, textvariable=status, wraplength=700).pack(fill="x", padx=10, pady=5)

    def set_table_headings(names):
        # The same table shows the spectrum (4 columns) or the signal (2 columns).
        table.configure(columns=names, displaycolumns=names)
        for name in names:
            table.heading(name, text=name)
            table.column(name, width=110, anchor="center")
        table.delete(*table.get_children())

    def read_sampling_frequency():
        # Ask the user for Fs (in Hz). It must be a positive number.
        text = sampling_frequency.get().strip()
        if not text:
            raise ValueError("Enter the sampling frequency (Hz) first.")
        value = float(text)
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Sampling frequency must be a positive number in Hz.")
        return value

    def draw_spectrum(amplitudes, phases, fs):
        # Top plot: frequency vs amplitude. Bottom plot: frequency vs phase.
        frequencies = frequencies_in_hz(len(amplitudes), fs)
        top_axes.clear()
        bottom_axes.clear()
        bottom_axes.axis("on")
        top_axes.set_title("Frequency vs Amplitude")
        top_axes.set_ylabel("Amplitude")
        top_axes.stem(frequencies, amplitudes)
        bottom_axes.set_title("Frequency vs Phase")
        bottom_axes.set_ylabel("Phase (radians)")
        bottom_axes.set_xlabel("Frequency (Hz)")
        bottom_axes.stem(frequencies, phases)
        top_axes.grid(True)
        bottom_axes.grid(True)
        canvas.draw_idle()

        set_table_headings(("k", "Frequency (Hz)", "Amplitude", "Phase"))
        for k, (frequency, amplitude, phase) in enumerate(zip(frequencies, amplitudes, phases)):
            table.insert("", "end", values=(k, f"{frequency:.6g}", f"{amplitude:.8g}", f"{phase:.8g}"))

    def load_signal():
        path = filedialog.askopenfilename(title="Choose signal", filetypes=[("Text files", "*.txt")])
        if not path:
            return
        try:
            kind, first_column, second_column = read_signal_file(path)
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot load signal", str(error), parent=page)
            return

        name = Path(path).name
        state["result"] = None
        if kind == "time":
            # Time signal: first column = index n, second column = value x(n).
            indices = [int(round(value)) for value in first_column]
            state["time"] = (indices, second_column)
            state["spectrum"] = None
            top_axes.clear()
            bottom_axes.clear()
            top_axes.set_title(f"Input signal: {name}")
            top_axes.set_xlabel("Sample index (n)")
            top_axes.set_ylabel("Amplitude")
            top_axes.stem(indices, second_column)
            top_axes.grid(True)
            bottom_axes.axis("off")
            canvas.draw_idle()
            set_table_headings(("n", "x(n)"))
            for index, value in zip(indices, second_column):
                table.insert("", "end", values=(index, f"{value:.8g}"))
            status.set(f"{name}: time signal, {len(second_column)} samples. Enter Fs and press DFT.")
        else:
            # Frequency signal: first column = amplitude, second column = phase.
            state["spectrum"] = from_amplitude_phase(first_column, second_column)
            state["time"] = None
            try:
                fs = read_sampling_frequency()
            except ValueError:
                fs = len(first_column)   # no Fs yet: Fs = N makes the x-axis just k
            draw_spectrum(first_column, second_column, fs)
            status.set(f"{name}: frequency signal, {len(first_column)} components. Press IDFT to reconstruct.")

    def run_dft():
        try:
            if state["time"] is None:
                raise ValueError("Load a time domain signal before running the DFT.")
            fs = read_sampling_frequency()
        except ValueError as error:
            messagebox.showerror("Check input", str(error), parent=page)
            return
        indices, samples = state["time"]
        spectrum = fourier_transform(samples)                 # the smart code, DFT mode
        amplitudes, phases = to_amplitude_phase(spectrum)
        state["spectrum"] = spectrum                          # keep it so IDFT can use it
        state["result"] = ("frequency", amplitudes, phases)
        draw_spectrum(amplitudes, phases, fs)
        status.set(
            f"DFT done: {len(samples)} samples, Fs = {fs:g} Hz, "
            f"frequency step = Fs/N = {fs / len(samples):.6g} Hz."
        )

    def run_idft():
        if state["spectrum"] is None:
            messagebox.showerror(
                "Check input", "Run the DFT or load a frequency signal first.", parent=page
            )
            return
        spectrum = state["spectrum"]
        signal = fourier_transform(spectrum, inverse=True)     # the smart code, IDFT mode
        samples = to_real_signal(signal)                       # real part, without float noise
        if state["time"] is not None:
            indices = state["time"][0]                         # reuse the original indices
            original = state["time"][1]
        else:
            indices = list(range(len(samples)))                # unknown: start from 0
            original = None
        state["result"] = ("time", indices, samples)

        top_axes.clear()
        bottom_axes.clear()
        top_axes.set_title("Reconstructed signal (IDFT)")
        top_axes.set_ylabel("Amplitude")
        top_axes.stem(indices, samples)
        top_axes.grid(True)
        if original is not None:
            bottom_axes.axis("on")
            bottom_axes.set_title("Original signal (for comparison)")
            bottom_axes.set_xlabel("Sample index (n)")
            bottom_axes.set_ylabel("Amplitude")
            bottom_axes.stem(indices, original, linefmt="C1-", markerfmt="C1o")
            bottom_axes.grid(True)
        else:
            top_axes.set_xlabel("Sample index (n)")
            bottom_axes.axis("off")
        canvas.draw_idle()

        set_table_headings(("n", "x(n)"))
        for index, value in zip(indices, samples):
            table.insert("", "end", values=(index, f"{value:.8g}"))
        status.set(f"IDFT done: reconstructed {len(samples)} samples.")

    def save_result():
        if state["result"] is None:
            messagebox.showerror("Nothing to save", "Run the DFT or IDFT first.", parent=page)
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

    ttk.Button(controls, text="Load Signal", command=load_signal).pack(side="left", padx=4)
    ttk.Label(controls, text="Sampling frequency (Hz)").pack(side="left", padx=(6, 2))
    ttk.Entry(controls, textvariable=sampling_frequency, width=8).pack(side="left", padx=2)
    ttk.Button(controls, text="DFT", command=run_dft).pack(side="left", padx=4)
    ttk.Button(controls, text="IDFT", command=run_idft).pack(side="left", padx=4)
    def run_tests():
        # Load task5/test_task5.py by its path and run the course test cases.
        import importlib.util

        test_path = Path(__file__).resolve().parent / "task5" / "test_task5.py"
        try:
            spec = importlib.util.spec_from_file_location("test_task5", test_path)
            tests = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(tests)
            results = tests.run_all_tests()
        except Exception as error:   # missing file, bad test file, etc.
            messagebox.showerror("Cannot run tests", str(error), parent=page)
            return
        lines = [f"{name}: {'PASSED' if passed else 'FAILED'}" for name, passed in results]
        if all(passed for _, passed in results):
            messagebox.showinfo("Test results", "\n".join(lines), parent=page)
        else:
            messagebox.showwarning("Test results", "\n".join(lines), parent=page)
        status.set(" | ".join(lines))

    ttk.Button(controls, text="Save Result", command=save_result).pack(side="left", padx=4)
    ttk.Button(controls, text="Run Tests", command=run_tests).pack(side="left", padx=4)

    bottom_axes.axis("off")
    return page
