import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import task7


FIR_DIR = ROOT / "FIR test cases"


def parse_spec(path):
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()

    type_name = values["FilterType"].lower()
    filter_type = {
        "low pass": "low",
        "high pass": "high",
        "band pass": "bandpass",
        "band stop": "bandstop",
    }[type_name]
    fs = float(values["FS"])
    stopatt = float(values["StopBandAttenuation"])
    transition = float(values["TransitionBand"])
    fc1 = float(values.get("FC", values.get("F1", 0)))
    fc2 = float(values.get("F2", 0))
    return filter_type, fs, fc1, fc2, stopatt, transition


def read_pairs(path):
    _, indices, values = task7.read_signal_file(path)
    return [int(round(value)) for value in indices], values


def test_coefficients(case_number):
    folder = FIR_DIR / f"Testcase {case_number}"
    spec = parse_spec(folder / "Filter Specifications.txt")
    coefficient_files = list(folder.glob("*Coefficients.txt"))
    if not coefficient_files:
        raise AssertionError("Coefficient fixture is missing")

    indices, values = task7.filter(*spec)
    expected_indices, expected_values = read_pairs(coefficient_files[0])
    if indices != expected_indices:
        raise AssertionError("Coefficient indices do not match")
    max_error = max(
        abs(actual - expected)
        for actual, expected in zip(values, expected_values)
    )
    if max_error > 1e-6:
        raise AssertionError(f"Coefficient max error: {max_error:.12g}")
    return True


def test_filtered_signal(case_number):
    folder = FIR_DIR / f"Testcase {case_number}"
    spec = parse_spec(folder / "Filter Specifications.txt")
    input_indices, input_values = read_pairs(folder / "ecg400.txt")
    output_indices, output_values = task7.fir1(
        input_indices, input_values, *spec
    )

    expected_files = list(folder.glob("ecg_*filtered.txt"))
    if not expected_files:
        raise AssertionError("Filtered output fixture is missing")
    expected_indices, expected_values = read_pairs(expected_files[0])
    if output_indices != expected_indices:
        raise AssertionError(
            f"Output index range mismatch: got {output_indices[0]}..{output_indices[-1]}, "
            f"expected {expected_indices[0]}..{expected_indices[-1]}"
        )
    max_error = max(
        abs(actual - expected)
        for actual, expected in zip(output_values, expected_values)
    )
    if max_error > 1e-3:
        raise AssertionError(f"Filtered signal max error: {max_error:.12g}")
    return True


def run_all_tests():
    tests = [
        ("FIR testcase 1 - low-pass coefficients", lambda: test_coefficients(1)),
        ("FIR testcase 2 - low-pass filtering", lambda: test_filtered_signal(2)),
        ("FIR testcase 3 - high-pass coefficients", lambda: test_coefficients(3)),
        ("FIR testcase 4 - high-pass filtering", lambda: test_filtered_signal(4)),
        ("FIR testcase 5 - band-pass coefficients", lambda: test_coefficients(5)),
        ("FIR testcase 6 - band-pass filtering", lambda: test_filtered_signal(6)),
        ("FIR testcase 7 - band-stop coefficients", lambda: test_coefficients(7)),
        ("FIR testcase 8 - band-stop filtering", lambda: test_filtered_signal(8)),
    ]
    results = []
    for name, test in tests:
        try:
            test()
            results.append((name, True))
        except Exception as error:
            print(f"{name}: FAILED: {error}", file=sys.stderr)
            results.append((name, False))
    return results


if __name__ == "__main__":
    results = run_all_tests()
    for name, passed in results:
        print(f"{name}: {'PASSED' if passed else 'FAILED'}")
    raise SystemExit(0 if all(passed for _, passed in results) else 1)
