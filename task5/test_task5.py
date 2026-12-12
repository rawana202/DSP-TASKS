import sys
import tempfile
from pathlib import Path

# Folders: this file is in "DSP TASKS/task5", task5.py is one level up,
# and the course files are in "task5/Test Cases".
HERE = Path(__file__).resolve().parent
CASES = HERE / "Test Cases"
sys.path.insert(0, str(CASES))         # so we can import signalcompare.py
sys.path.insert(0, str(HERE.parent))   # so we can import task5.py

import task5
from signalcompare import RoundPhaseShift, SignalComapreAmplitude, SignalComaprePhaseShift


def read_output_file(path):
    # Steps 1 + 2: read an output file and put its two columns in two lists.
    # For a frequency file the columns are (amplitude, phase).
    # For a time file the columns are (index, value).
    kind, first_list, second_list = task5.read_signal_file(path)
    return first_list, second_list


def test_dft():
    # Run OUR DFT on the course input signal.
    _, indices, samples = task5.read_signal_file(CASES / "DFT" / "input_Signal_DFT.txt")
    spectrum = task5.fourier_transform(samples)                 # smart code, DFT mode
    amplitudes, phases = task5.to_amplitude_phase(spectrum)

    # Save our result as an output file (the same as the Save Result button)...
    with tempfile.TemporaryDirectory() as folder:
        our_file = Path(folder) / "Our_Output_DFT.txt"
        task5.write_signal_file(our_file, "frequency", amplitudes, phases)
        # ...then read it back into two lists (steps 1 + 2).
        our_amplitude, our_phase = read_output_file(our_file)

    # Steps 1 + 2 for the expected (correct) output file.
    expected_amplitude, expected_phase = read_output_file(
        CASES / "DFT" / "Output_Signal_DFT_A,Phase.txt"
    )

    # Step 3: run each function in signalcompare.py.
    # SignalComapreAmplitude also checks "exactly equal", and tiny computer
    # leftovers (like ...156 vs ...150 at the 15th digit) would fail it.
    # So we round BOTH lists to 10 decimals first, the same way for both.
    expected_amplitude = [round(value, 10) for value in expected_amplitude]
    our_amplitude = [round(value, 10) for value in our_amplitude]
    amplitude_ok = SignalComapreAmplitude(expected_amplitude, our_amplitude)
    # RoundPhaseShift moves every phase into [0, 2*pi), so -pi and +pi
    # (the same angle) become the same number before comparing.
    expected_phase = [RoundPhaseShift(phase) for phase in expected_phase]
    our_phase = [RoundPhaseShift(phase) for phase in our_phase]
    phase_ok = SignalComaprePhaseShift(expected_phase, our_phase)

    print(f"DFT amplitude compare: {amplitude_ok}")
    print(f"DFT phase compare:     {phase_ok}")

    # Step 4: the test passes only if BOTH functions return True.
    if amplitude_ok and phase_ok:
        print("DFT test passed successfully")
        return True
    print("DFT test failed")
    return False


def test_idft():
    # Steps 1 + 2: read the IDFT input file into two lists (amplitude, phase).
    amplitudes, phases = read_output_file(CASES / "IDFT" / "Input_Signal_IDFT_A,Phase.txt")

    # Run OUR IDFT: build X(k) from amplitude + phase, then use the smart code in IDFT mode.
    spectrum = task5.from_amplitude_phase(amplitudes, phases)
    our_samples = task5.to_real_signal(task5.fourier_transform(spectrum, inverse=True))
    our_indices = list(range(len(our_samples)))

    # Steps 1 + 2 for the expected output: the original time signal.
    expected_indices, expected_samples = read_output_file(
        CASES / "IDFT" / "Output_Signal_IDFT.txt"
    )

    # Step 3: run the compare function on the indices and on the values.
    indices_ok = SignalComapreAmplitude(expected_indices, our_indices)
    samples_ok = SignalComapreAmplitude(expected_samples, our_samples)

    print(f"IDFT indices compare:  {indices_ok}")
    print(f"IDFT values compare:   {samples_ok}")

    # Step 4: the test passes only if BOTH return True.
    if indices_ok and samples_ok:
        print("IDFT test passed successfully")
        return True
    print("IDFT test failed")
    return False


def run_all_tests():
    # Used by the "Run Tests" button in the GUI.
    return [("DFT test", test_dft()), ("IDFT test", test_idft())]


if __name__ == "__main__":
    run_all_tests()
