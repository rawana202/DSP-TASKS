import sys
from pathlib import Path

# This file is in "DSP TASKS/task6"; task6.py is one level up.
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "Point1 Correlation"))   # so we can import CompareSignal.py
sys.path.insert(0, str(HERE.parent))                   # so we can import task6.py

import task6
from CompareSignal import Compare_Signals


def test_correlation():
    # Point 1: correlate the two input signals and compare with CorrOutput.txt
    folder = HERE / "Point1 Correlation"
    _, signal1 = task6.read_signal(folder / "Corr_input signal1.txt")
    _, signal2 = task6.read_signal(folder / "Corr_input signal2.txt")
    our_samples = task6.correlate(signal1, signal2)
    our_indices = list(range(len(our_samples)))
    # The course compare function prints "passed" or "failed".
    Compare_Signals(str(folder / "CorrOutput.txt"), our_indices, our_samples)
    # Our own check with the same rule (values within 0.01), to return True/False.
    expected_indices, expected_samples = task6.read_signal(folder / "CorrOutput.txt")
    return our_indices == expected_indices and all(
        abs(a - b) < 0.01 for a, b in zip(our_samples, expected_samples)
    ) and len(our_samples) == len(expected_samples)


def test_time_delay():
    # Point 2: Fs = 100, expected delay = 5/100 = 0.05 seconds
    folder = HERE / "Point2 Time analysis"
    _, signal1 = task6.read_signal(folder / "TD_input signal1.txt")
    _, signal2 = task6.read_signal(folder / "TD_input signal2.txt")
    lag, delay, _ = task6.time_delay(signal1, signal2, 100)
    print(f"Time delay: lag = {lag} samples, delay = {delay} s (expected 5/100 = 0.05)")
    passed = abs(delay - 5 / 100) < 1e-9
    print("Time delay test passed successfully" if passed else "Time delay test failed")
    return passed


def test_classification():
    # Point 3: Class A = Class 1 (down movement), Class B = Class 2 (up movement)
    folder = HERE / "point3 Files"
    class_a = [task6.read_signal(path)[1] for path in sorted((folder / "Class 1").glob("*.txt"))]
    class_b = [task6.read_signal(path)[1] for path in sorted((folder / "Class 2").glob("*.txt"))]
    results = []
    for test_file in sorted((folder / "Test Signals").glob("*.txt")):
        _, test_samples = task6.read_signal(test_file)
        winner, score_a, score_b = task6.classify(test_samples, class_a, class_b)
        movement = "down" if winner == "Class A" else "up"
        print(f"{test_file.name}: Class A avg = {score_a:.4f}, Class B avg = {score_b:.4f}"
              f" -> {winner} ({movement} movement)")
        results.append(f"{test_file.stem} = {winner} ({movement})")
    return ", ".join(results)


def run_all_tests():
    # Used by the "Run Tests" button in the GUI.
    return [
        ("Correlation test", "PASSED" if test_correlation() else "FAILED"),
        ("Time delay test", "PASSED" if test_time_delay() else "FAILED"),
        ("Classification", test_classification()),
    ]


if __name__ == "__main__":
    run_all_tests()
