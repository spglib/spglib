import numpy as np
import pytest
from spglib.error import SpglibError
from spglib.utils import _expand_cell


@pytest.mark.parametrize(
    "cell, message",
    [
        # Failures in cell size
        pytest.param(
            ([], [], [], [], []),
            "cell has to be a tuple of 3 or 4 elements.",
            id="cell-shape",
        ),
        # Failures in numbers
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [1.0]),
            "numbers has to be an array-like of integers.",
            id="numbers-integer-but-float",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [1.5]),
            "numbers has to be an array-like of integers.",
            id="numbers-actual-float",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), np.array([1.0])),
            "numbers has to be an array-like of integers.",
            id="numbers-float-numpy-array",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [np.nan]),
            "numbers has to be an array-like of integers.",
            id="numbers-nan",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [np.inf]),
            "numbers has to be an array-like of integers.",
            id="numbers-infinity",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [True]),
            "numbers has to be an array-like of integers.",
            id="numbers-boolean",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), ["1"]),
            "numbers has to be an array-like of integers.",
            id="numbers-string",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [1 + 0j]),
            "numbers has to be an array-like of integers.",
            id="numbers-complex",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), np.array([1], dtype=object)),
            "numbers has to be an array-like of integers.",
            id="numbers-object-numpy-array",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), 1),
            r"numbers has to be a \(num_atoms,\) array.",
            id="numbers-scalar",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [[1]]),
            r"numbers has to be a \(num_atoms,\) array.",
            id="numbers-two-dimensional",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [[1, 2], [3]]),
            "setting an array element with a sequence. The requested array has an "
            r"inhomogeneous shape after 1 dimensions. The detected shape was \(2,\) \+ "
            "inhomogeneous part.",
            id="ragged",
        ),
    ],
)
def test_expand_cell_invalid(cell, message):
    """Reject unsupported species dtypes and shapes without coercion."""
    with pytest.raises(SpglibError, match=message):
        _expand_cell(cell)


@pytest.mark.parametrize(
    "cell",
    [
        # numbers
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [1]),
            id="numbers-list",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), (1,)),
            id="numbers-tuple",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), np.array([1], dtype=np.int16)),
            id="numbers-numpy-array-int16",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), np.array([1], dtype=np.int32)),
            id="numbers-numpy-arrary-int32",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), np.array([1], dtype=np.int64)),
            id="numbers-numpy-arrary-int64",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), np.array([1], dtype=np.uint8)),
            id="numbers-numpy-arrary-int8",
        ),
        pytest.param(
            (np.eye(3), np.array([[0.0, 0.0, 0.0]]), [-1]),
            id="numbers-non-positive",
        ),
    ],
)
def test_expand_cell_valid(cell):
    """Expand cell should be valid under multiple input formats."""
    _expand_cell(cell)
