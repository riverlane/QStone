"""Tests for computation types"""

import os
import shutil

import glob
import numpy as np
import pytest
import importlib
import functools

from qstone.connectors import connector
from qstone.apps import get_computation_src
from qstone.generators.generator import _to_bytes

DEFAULT_CONNECTOR = connector.Connector(
    connector.ConnectorType.NO_LINK, "RANDOM", "0", "0", "0", "0", "QPU0", None
)


def _get_file(regex):
    return glob.glob(regex)[0]


@pytest.fixture()
def env(tmp_path):
    """Fixture to set environment variables"""
    os.environ["JOB_ID"] = "test"
    os.environ["PROG_ID"] = "test"
    os.environ["QS_USER"] = "test"
    os.environ["PROFILE_PATH"] = str(tmp_path.absolute())
    os.environ["OUTPUT_PATH"] = str(tmp_path.absolute())
    os.environ["NUM_QUBITS"] = "2"
    os.environ["NUM_SHOTS"] = "12"
    os.environ["CONNECTIVITY_QPU_MODE"] = "RANDOM"
    os.environ["CONNECTIVITY_TARGET"] = "QPU0"
    os.environ["APP_ARGS"] = (
        "gASVOwAAAAAAAAB9lCiMC2Fub3RoZXJfb25llF2UKIwEYmxhaJSMBWJsYWgylGWMBGhlbHCUfZSMBmhlbHBtZZRLBXN1Lg=="
    )


def skip_if_package_missing(package_name):
    """
    Decorator factory to skip tests if a specific package is not installed.

    Args:
        package_name (str): Name of the package to check for

    Returns:
        Decorator function that will skip the test if the package is missing

    Usage:
        @skip_if_package_missing('mpi4py')
        def test_mpi_functionality():
            # Test that requires mpi4py
            ...

    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Check if the package is installed
            has_package = importlib.util.find_spec(package_name) is not None
            if not has_package:
                pytest.skip(f"Test requires {package_name} which is not installed")
            return func(*args, **kwargs)

        return wrapper

    return decorator


def test_app_logs_failures(tmp_path, env):
    with pytest.raises(Exception) as e_info:
        compute_src = get_computation_src("RB").from_json()
        # This should fail due to the lack of npz file
        profile_file = os.path.join(tmp_path, "job_test_POST_RB*.json")
        compute_src.post(tmp_path)
        print(os.listdir(tmp_path))
        with open(_get_file(profile_file), "r") as fir:
            assert '"success": false' in fir.read()


def test_pre_RB(tmp_path, env):
    tmp_path.mkdir(exist_ok=True)
    run_file = tmp_path / "RB_run_test.npz"
    compute_src = get_computation_src("RB").from_json()
    compute_src.pre(tmp_path)

    # Check profile file
    profile_file = os.path.join(tmp_path, "job_test_PRE_RB*.json")
    with open(_get_file(profile_file), "r") as fir:
        assert '"success": true' in fir.read()
    # Check generated file
    vals = np.load(run_file)


def test_post_RB(tmp_path, env):
    shutil.copyfile("tests/data/apps/RB_run_test.npz", tmp_path / "RB_run_test.npz")
    compute_src = get_computation_src("RB").from_json()
    report_file = tmp_path / "RB_report_test.txt"
    compute_src.post(tmp_path)
    assert os.path.isfile(report_file)


def test_call_pre_PyMatching(tmp_path, env):
    """Test execution of pre step of PyMatching computation"""
    compute_src = get_computation_src("PyMatching").from_json()
    compute_src.pre(tmp_path)
    assert compute_src.num_shots == 12, "Wrong number of shots"


def test_pre_PyMatching_writes_stim(tmp_path, env):
    """Test stim circuit write pre step of PyMatching computation"""
    compute_src = get_computation_src("PyMatching").from_json()
    circuit_path = compute_src.pre(tmp_path)
    expected_stim = f"{circuit_path}.stim"
    assert os.path.exists(expected_stim)


def test_pre_PyMatching_writes_qasm(tmp_path, env):
    """Test qasm circuit write pre step of PyMatching computation"""
    compute_src = get_computation_src("PyMatching").from_json()
    circuit_path = compute_src.pre(tmp_path)
    expected_qasm = f"{circuit_path}.qasm"
    assert os.path.exists(expected_qasm)


@pytest.mark.depends(on=["test_call_pre_PyMatching"])
def test_call_run_PyMatching(tmp_path, env):
    """Test execution of run step of PyMatching computation"""
    compute_src = get_computation_src("PyMatching").from_json()
    compute_src.pre(tmp_path)
    compute_src.run(tmp_path, DEFAULT_CONNECTOR)
    assert compute_src.num_shots == 12, "Wrong number of shots"


def test_PyMatching_writes_syndromes(tmp_path, env):
    """Test syndrome write run step of PyMatching computation"""
    compute_src = get_computation_src("PyMatching").from_json()
    compute_src.pre(tmp_path)
    syndrome_path = os.path.join(
        tmp_path, f"PyMatching_{os.environ['JOB_ID']}_syndromes.npz"
    )
    compute_src.run(tmp_path, DEFAULT_CONNECTOR)
    compute_src.post(tmp_path)
    print(os.listdir(tmp_path))
    assert os.path.exists(syndrome_path)


@pytest.mark.depends(on=["test_call_run_PyMatching"])
def test_call_post_PyMatching(tmp_path, env):
    """Test execution of post step of PyMatching computation"""
    compute_src = get_computation_src("PyMatching").from_json()
    compute_src.pre(tmp_path)
    compute_src.run(tmp_path, DEFAULT_CONNECTOR)
    compute_src.post(tmp_path)


@skip_if_package_missing("mpi4py")
def test_call_pre_QBC(tmp_path, env):
    """Test execution of pre step of QBC computation"""
    compute_src = get_computation_src("QBC").from_json()
    # Initialise
    compute_src.rank = 0
    compute_src.pre(tmp_path)
    data_path = os.path.join(tmp_path, f"qbc_run_{os.environ['JOB_ID']}.npz")
    assert os.path.exists(data_path)


@pytest.mark.depends(on=["test_call_pre_QBC"])
def test_call_run_QBC(tmp_path, env):
    """Test execution of run step of QBC computation"""
    compute_src = get_computation_src("QBC").from_json()
    # Initialise
    compute_src.rank = 0
    data_path = os.path.join(tmp_path, f"qbc_run_{os.environ['JOB_ID']}.npz")
    shutil.copyfile("tests/data/apps/qbc_run_test.npz", data_path)
    compute_src.run(tmp_path, DEFAULT_CONNECTOR)
    model = np.load(data_path, allow_pickle=True)
    print(model)
    assert os.path.exists(data_path)


@pytest.mark.depends(on=["test_call_run_QBC"])
def test_call_post_QBC(tmp_path, env):
    """Test execution of post step of QBC computation"""
    compute_src = get_computation_src("QBC").from_json()
    # Initialise
    compute_src.rank = 0
    data_path = os.path.join(tmp_path, f"qbc_run_{os.environ['JOB_ID']}.npz")
    shutil.copyfile("tests/data/apps/qbc_run_test.npz", data_path)
    compute_src.post(tmp_path)
    assert os.path.exists(data_path)


def test_pre_custom_app(tmp_path, env):
    """capability to call custom application"""
    os.environ["APP_ARGS"] = _to_bytes({"content": "5"})
    compute_src = get_computation_src("tests.data.apps.custom1.Custom1").from_json()
    compute_src.pre(tmp_path)
    assert os.path.exists(os.path.join(tmp_path, "pre.txt"))


def test_qasm_circuit_random_sample_multidigit_and_named_registers():
    """Verify multi-digit qubit indices and non-'q' register names are parsed intact."""
    from qstone.utils.utils import qasm_circuit_random_sample

    qasm = (
        "OPENQASM 2.0;\n"
        "qreg q[13];\n"
        "qreg anc[13];\n"
        "creg c[4];\n"
        "measure q[0] -> c[0];\n"
        "measure q[9] -> c[1];\n"
        "measure q[10] -> c[2];\n"
        "measure anc[12] -> c[3];\n"
    )
    out = qasm_circuit_random_sample(qasm, repetitions=2)
    assert out["mapping"] == [0, 9, 10, 12]


def test_pymatching_run_slices_syndrome_and_obs_columns(tmp_path, env):
    """Verify PyMatching.run slices columns inclusively rather than rows."""
    qasm = "OPENQASM 2.0;\ncreg dets[12];\ncreg obs[1];\n"
    (tmp_path / "PyMatching_test.qasm").write_text(qasm, encoding="utf-8")

    # 5 shots x 13 bits: first 12 columns are detectors, column 12 is observable.
    shots = [[(r + c) % 2 for c in range(13)] for r in range(5)]

    class _FakeConnector:
        def run(self, qasm, reps):
            return {"measurements": shots}

    compute_src = get_computation_src("PyMatching").from_json()
    compute_src.run(str(tmp_path), _FakeConnector())

    with np.load(tmp_path / "PyMatching_test_syndromes.npz") as data:
        np.testing.assert_array_equal(
            data["syn"], np.asarray(shots, dtype=bool)[:, :12]
        )
        np.testing.assert_array_equal(
            data["obs"], np.asarray(shots, dtype=bool)[:, 12:]
        )


def test_pymatching_run_handles_empty_and_single_flat_shot(tmp_path, env):
    """Verify PyMatching.run preserves 2-D output shapes for empty and 1-D single-shot results."""
    qasm = "OPENQASM 2.0;\ncreg dets[12];\ncreg obs[1];\n"
    (tmp_path / "PyMatching_test.qasm").write_text(qasm, encoding="utf-8")

    class _FakeConnector:
        def __init__(self, measurements):
            self._measurements = measurements

        def run(self, qasm, reps):
            return {"measurements": self._measurements}

    compute_src = get_computation_src("PyMatching").from_json()

    compute_src.run(str(tmp_path), _FakeConnector([]))
    with np.load(tmp_path / "PyMatching_test_syndromes.npz") as data:
        assert data["syn"].shape == (0, 12)
        assert data["obs"].shape == (0, 1)

    flat_shot = [i % 2 for i in range(13)]
    compute_src.run(str(tmp_path), _FakeConnector(flat_shot))
    with np.load(tmp_path / "PyMatching_test_syndromes.npz") as data:
        np.testing.assert_array_equal(
            data["syn"], np.asarray([flat_shot], dtype=bool)[:, :12]
        )
        np.testing.assert_array_equal(
            data["obs"], np.asarray([flat_shot], dtype=bool)[:, 12:]
        )
