from __future__ import annotations

from itertools import product

import numpy as np
import pytest
from spglib import (
    SpglibMagneticDataset,
    get_magnetic_spacegroup_type,
    get_magnetic_spacegroup_type_from_symmetry,
    get_magnetic_symmetry,
    get_magnetic_symmetry_dataset,
    get_magnetic_symmetry_from_database,
    get_symmetry_dataset,
)


@pytest.fixture(
    params=[
        (uni_number, anti_translation, hall_number, axes)
        for uni_number, anti_translation in [
            (282, (0, 0, 0.5)),
            (283, (0.5, 0, 0)),
            (284, (0, 0.5, 0.5)),
        ]
        for hall_number, axes in [
            (182, (0, 1, 2)),  # Ccc2, abc
            (183, (2, 0, 1)),  # A2aa, cab
            (184, (1, 2, 0)),  # Bb2b, bca
        ]
    ],
    ids=lambda param: f"uni-{param[0]}-hall-{param[2]}",
)
def ccc2_type4_operations(request):
    """Construct BNS 37.184-37.186 independently of the operation database."""
    uni_number, anti_translation, hall_number, axes = request.param
    rotations, translations, time_reversals = [], [], []
    # Unprimed generators: 2z, a c-glide normal to x, and C centering.
    # Only the additional anti-translation carries time reversal.
    for twofold, glide, centering, time_reversal in product(range(2), repeat=4):
        rotation = np.diag([(-1) ** (twofold + glide), (-1) ** twofold, 1])
        translation = np.array([centering / 2, centering / 2, glide / 2])
        translation += time_reversal * np.array(anti_translation)
        rotations.append(rotation[np.ix_(axes, axes)])
        translations.append(translation[list(axes)] % 1)
        time_reversals.append(time_reversal)
    return (
        uni_number,
        hall_number,
        np.array(rotations),
        np.array(translations),
        np.array(time_reversals),
    )


def test_ccc2_type4_database(ccc2_type4_operations):
    """Check every affected setting and its magnetic type round trip (#633)."""
    uni_number, hall_number, rotations, translations, time_reversals = (
        ccc2_type4_operations
    )
    symmetry = get_magnetic_symmetry_from_database(uni_number, hall_number)
    assert len(symmetry["rotations"]) == 16

    def operation_set(rotations, translations, time_reversals):
        return {
            (tuple(rotation.ravel()), tuple(translation % 1), int(time_reversal))
            for rotation, translation, time_reversal in zip(
                rotations, translations, time_reversals
            )
        }

    assert operation_set(**symmetry) == operation_set(
        rotations, translations, time_reversals
    )
    msg_type = get_magnetic_spacegroup_type_from_symmetry(**symmetry)
    assert msg_type.uni_number == uni_number


def test_ccc2_type4_dataset(ccc2_type4_operations):
    """Identify structures generated from the corrected Ccc2 operations (#633)."""
    uni_number, _, rotations, translations, time_reversals = ccc2_type4_operations
    positions, numbers, magmoms = [], [], []
    # Two generic orbits avoid accidental additional symmetries.
    for species, position, moment in [
        (1, [0.137, 0.219, 0.317], [0.41, 0.53, 0.67]),
        (2, [0.271, 0.113, 0.419], [0.37, -0.61, 0.43]),
    ]:
        for rotation, translation, time_reversal in zip(
            rotations, translations, time_reversals
        ):
            positions.append((rotation @ position + translation) % 1)
            numbers.append(species)
            magmoms.append(
                (-1) ** time_reversal * np.linalg.det(rotation) * (rotation @ moment)
            )
    # Exercise a nonstandard origin as well as the three axis settings.
    positions = (np.array(positions) + [0.173, 0.287, 0.391]) % 1
    lattice = np.diag([4.0, 5.0, 6.0])
    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    assert dataset.uni_number == uni_number
    assert dataset.msg_type == 4
    assert dataset.n_operations == 16
    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


@pytest.mark.parametrize(
    "uni_number, centering, glide",
    [
        (101, "P", (0, 0, 0)),  # P2'2'2
        (178, "P", (0, 0, 0.5)),  # Pc'c2'
        (235, "P", (0.5, 0.5, 0)),  # Pb'a2'
        (256, "P", (0.5, 0.5, 0.5)),  # Pn'n2'
        (265, "C", (0, 0, 0)),  # Cm'm2'
        (280, "C", (0, 0, 0.5)),  # Cc'c2'
        (319, "F", (0, 0, 0)),  # Fm'm2'
        (324, "F", (0.25, 0.25, 0.25)),  # Fd'd2'
        (329, "I", (0, 0, 0)),  # Im'm2'
    ],
)
def test_orthorhombic_bns_priming(uni_number, centering, glide):
    """Compare the standard-setting operations with the ISO-MAG BNS table (#658)."""
    zero = (0, 0, 0)
    shifts = {
        "P": [zero],
        "C": [zero, (0.5, 0.5, 0)],
        "F": [zero, (0, 0.5, 0.5), (0.5, 0, 0.5), (0.5, 0.5, 0)],
        "I": [zero, (0.5, 0.5, 0.5)],
    }
    # https://iso.byu.edu/magnetic_table_bns.txt
    if uni_number == 101:
        representatives = [
            ((1, 1, 1), zero, 0),
            ((1, -1, -1), zero, 1),
            ((-1, 1, -1), zero, 1),
            ((-1, -1, 1), zero, 0),
        ]
    else:
        representatives = [
            ((1, 1, 1), zero, 0),
            ((-1, -1, 1), zero, 1),
            ((-1, 1, 1), glide, 1),
            ((1, -1, 1), glide, 0),
        ]
    expected = {
        (tuple(np.diag(diagonal).ravel()), tuple((np.array(t) + shift) % 1), prime)
        for diagonal, t, prime in representatives
        for shift in shifts[centering]
    }
    symmetry = get_magnetic_symmetry_from_database(uni_number)
    actual = {
        (tuple(r.ravel()), tuple(t % 1), prime)
        for r, t, prime in zip(
            symmetry["rotations"], symmetry["translations"], symmetry["time_reversals"]
        )
    }
    assert len(symmetry["rotations"]) == len(expected)
    assert actual == expected


@pytest.mark.parametrize("unprimed_axis", [0, 1, 2])
def test_identify_p222_with_two_primed_axes(unprimed_axis):
    """Any choice of the unprimed twofold axis identifies BNS 16.3."""
    rotations = [np.diag(d) for d in [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]]
    time_reversals = [0, 1, 1, 1]
    time_reversals[1 + unprimed_axis] = 0
    msg_type = get_magnetic_spacegroup_type_from_symmetry(
        rotations, np.zeros((4, 3)), time_reversals
    )
    assert msg_type.uni_number == 101


def _check_magnetic_spacegroup_type(
    dataset: SpglibMagneticDataset, lattice: np.ndarray, uni_number: int
):
    msg_type = get_magnetic_spacegroup_type_from_symmetry(
        rotations=dataset.rotations,
        translations=dataset.translations,
        time_reversals=dataset.time_reversals,
        lattice=lattice,
    )
    assert msg_type.uni_number == uni_number


def test_type1():
    # 0.107_Ho2Ge2O7.mcif
    # Type-I: 92.111 P 4abw 2nw
    lattice = np.diag([6.8083, 6.8083, 12.3795])
    positions = np.array(
        [
            [0.87664, 0.35295, 0.13499],
            [0.14705, 0.37664, 0.38499],
            [0.85295, 0.62336, 0.88499],
            [0.37664, 0.14705, 0.61501],
            [0.62336, 0.85295, 0.11501],
            [0.12336, 0.64705, 0.63499],
            [0.35295, 0.87664, 0.86501],
            [0.64705, 0.12336, 0.36501],
        ],
    )
    numbers = [0, 0, 0, 0, 0, 0, 0, 0]
    magmoms = np.array(
        [
            [1.67, -8.9, 0.0],
            [8.9, 1.67, 0.0],
            [-8.9, -1.67, 0.0],
            [1.67, 8.9, 0.0],
            [-1.67, -8.9, 0.0],
            [-1.67, 8.9, 0.0],
            [-8.9, 1.67, 0.0],
            [8.9, -1.67, 0.0],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 771  # BNS=92.111
    assert dataset.hall_number == 369
    assert dataset.msg_type == 1
    assert dataset.uni_number == uni_number
    # all dataset['time_reversals'] should be False
    assert not np.any(dataset.time_reversals)

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_type3():
    # MAGNDATA 0.101_Mn2GeO4.mcif
    # Type-III
    # BNS: Pn'm'a" (62.446)
    # MHall: -P 2ac 2n'
    lattice = np.array(
        [
            [1.06949000e01, 0.00000000e00, 0.00000000e00],
            [3.84998337e-16, 6.28750000e00, 0.00000000e00],
            [3.09590711e-16, 3.09590711e-16, 5.05600000e00],
        ],
    )
    positions = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.5, 0.0, 0.5],
            [0.5, 0.5, 0.5],
            [0.0, 0.5, 0.0],
            [0.2794, 0.25, 0.9906],
            [0.2206, 0.75, 0.4906],
            [0.7206, 0.75, 0.0094],
            [0.7794, 0.25, 0.5094],
        ],
    )
    numbers = [0, 0, 0, 0, 0, 0, 0, 0]
    magmoms = np.array(
        [
            [3.0, 0.4, 0.0],
            [-3.0, -0.4, 0.0],
            [-3.0, 0.4, 0.0],
            [3.0, -0.4, 0.0],
            [4.5, 0.0, 0.0],
            [-4.5, 0.0, 0.0],
            [4.5, 0.0, 0.0],
            [-4.5, 0.0, 0.0],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 544
    assert dataset.hall_number == 292
    assert dataset.msg_type == 3
    assert dataset.uni_number == uni_number

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_monoclinic():
    # MAGNDATA 0.103_Mn2GeO4.mcif
    # Type-I
    # unique axis-c
    a = 10.69260000
    b = 6.28510000
    c = 5.05570000
    lattice = np.diag([a, b, c])
    positions = np.array(
        [
            [0.00000000, 0.00000000, 0.00000000],
            [0.50000000, 0.00000000, 0.50000000],
            [0.00000000, 0.50000000, 0.00000000],
            [0.50000000, 0.50000000, 0.50000000],
            [0.27940000, 0.25000000, 0.99030000],
            [0.22060000, 0.75000000, 0.49030000],
            [0.72060000, 0.75000000, 0.00970000],
            [0.77940000, 0.25000000, 0.50970000],
        ],
    )
    numbers = np.array([0, 0, 0, 0, 0, 0, 0, 0])
    magmoms = np.array(
        [
            [1.90000000, 2.80000000, 0.30000000],
            [-1.90000000, -2.80000000, 0.30000000],
            [1.70000000, 2.40000000, -0.30000000],
            [-1.70000000, -2.40000000, -0.30000000],
            [2.90000000, 3.40000000, 0.00000000],
            [-2.90000000, -3.40000000, 0.00000000],
            [2.90000000, 3.40000000, 0.00000000],
            [-2.90000000, -3.40000000, 0.00000000],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 82  # BNS: 14.75
    assert dataset.msg_type == 1
    assert dataset.uni_number == uni_number
    assert np.allclose(
        dataset.transformation_matrix,
        np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]]),
    )
    std_rotation_expect = np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]])
    assert np.allclose(dataset.std_rotation_matrix, std_rotation_expect)
    std_lattice_expect = np.diag([b, c, a])
    assert np.allclose(dataset.std_lattice, std_lattice_expect)
    std_positions_expect = np.array(
        [
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.50000000, 0.50000000],
            [0.50000000, 0.00000000, 0.00000000],
            [0.50000000, 0.50000000, 0.50000000],
            [0.75000000, 0.99030000, 0.72060000],
            [0.25000000, 0.49030000, 0.77940000],
            [0.25000000, 0.00970000, 0.27940000],
            [0.75000000, 0.50970000, 0.22060000],
        ],
    )
    assert np.allclose(dataset.std_positions, std_positions_expect)
    assert np.allclose(dataset.std_tensors, magmoms[:, [1, 2, 0]] * [-1, 1, -1])

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_centered_monoclinic():
    # MAGNDATA: 0.208_TlFe1.6Se2.mcif
    lattice = np.array(
        [
            [8.62700000, 0.00000000, 0.00000000],
            [0.00000000, 8.62700000, 0.00000000],
            [0.00000000, 0.00000000, 13.82200000],
        ],
    )
    positions = np.array(
        [
            [0.09250000, 0.19644000, 0.24573000],
            [0.59250000, 0.69644000, 0.74573000],
            [0.09250000, 0.19644000, 0.75427000],
            [0.59250000, 0.69644000, 0.25427000],
            [0.90750000, 0.80356000, 0.24573000],
            [0.40750000, 0.30356000, 0.74573000],
            [0.90750000, 0.80356000, 0.75427000],
            [0.40750000, 0.30356000, 0.25427000],
            [0.80356000, 0.09250000, 0.24573000],
            [0.30356000, 0.59250000, 0.74573000],
            [0.80356000, 0.09250000, 0.75427000],
            [0.30356000, 0.59250000, 0.25427000],
            [0.19644000, 0.90750000, 0.24573000],
            [0.69644000, 0.40750000, 0.74573000],
            [0.19644000, 0.90750000, 0.75427000],
            [0.69644000, 0.40750000, 0.25427000],
        ],
    )
    numbers = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    magmoms = np.array(
        [
            [2.67400000, -1.33700000, 0.00000000],
            [2.67400000, -1.33700000, 0.00000000],
            [-2.67400000, 1.33700000, 0.00000000],
            [-2.67400000, 1.33700000, 0.00000000],
            [2.67400000, -1.33700000, 0.00000000],
            [2.67400000, -1.33700000, 0.00000000],
            [-2.67400000, 1.33700000, 0.00000000],
            [-2.67400000, 1.33700000, 0.00000000],
            [2.67400000, -1.33700000, 0.00000000],
            [2.67400000, -1.33700000, 0.00000000],
            [-2.67400000, 1.33700000, 0.00000000],
            [-2.67400000, 1.33700000, 0.00000000],
            [2.67400000, -1.33700000, 0.00000000],
            [2.67400000, -1.33700000, 0.00000000],
            [-2.67400000, 1.33700000, 0.00000000],
            [-2.67400000, 1.33700000, 0.00000000],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 67
    assert dataset.uni_number == uni_number

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_trigonal():
    # MAGNDATA: 0.108_Mn3Ir.mcif
    # hall_number=459 (166:R)
    # Type-III, BNS: 166.101
    lattice = np.array(
        [
            [3.77000000, 0.00000000, 0.00000000],
            [0.00000000, 3.77000000, 0.00000000],
            [0.00000000, 0.00000000, 3.77000000],
        ],
    )
    positions = np.array(
        [
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.50000000, 0.50000000],
            [0.50000000, 0.00000000, 0.50000000],
            [0.50000000, 0.50000000, 0.00000000],
        ],
    )
    numbers = np.array([0, 1, 1, 1])
    magmoms = np.array(
        [
            [0.00000000, 0.00000000, 0.00000000],
            [2.00000000, -1.00000000, -1.00000000],
            [-1.00000000, 2.00000000, -1.00000000],
            [-1.00000000, -1.00000000, 2.00000000],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 1331
    assert dataset.uni_number == uni_number
    assert dataset.hall_number == 458  # choose hexagonal axes in default
    assert dataset.msg_type == 3
    assert len(dataset.time_reversals) == 12
    # Use hexagonal axes for standardized cell
    assert np.around(1 / np.linalg.det(dataset.transformation_matrix)) == 3
    assert dataset.std_positions.shape[0] == positions.shape[0] * 3
    assert dataset.std_types.shape[0] == numbers.shape[0] * 3
    assert dataset.std_tensors.shape[0] == magmoms.shape[0] * 3

    # Test hR with the standardized cell
    std_cell = (
        dataset.std_lattice,
        dataset.std_positions,
        dataset.std_types,
        dataset.std_tensors,
    )
    dataset2 = get_magnetic_symmetry_dataset(std_cell)
    assert dataset2.uni_number == 1331
    assert dataset2.hall_number == 458
    assert dataset2.n_operations == 12 * 3
    assert np.isclose(
        np.linalg.det(dataset2.primitive_lattice),
        np.linalg.det(lattice),
    )

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_conventional():
    # MAGNDATA: 0.110_Cr2O3.mcif
    # BNS: 15.87, MHall: C 2yc' -1'
    lattice = np.array(
        [
            [4.95700000, 0.00000000, 0.00000000],
            [-2.47850000, 4.29288793, 0.00000000],
            [0.00000000, 0.00000000, 13.59230000],
        ],
    )
    positions = np.array(
        [
            [0.00000000, 0.00000000, 0.34751000],
            [0.33333333, 0.66666667, 0.01417667],
            [0.66666667, 0.33333333, 0.68084333],
            [0.33333333, 0.66666667, 0.51417667],
            [0.66666667, 0.33333333, 0.18084333],
            [0.00000000, 0.00000000, 0.84751000],
            [0.33333333, 0.66666667, 0.81915667],
            [0.00000000, 0.00000000, 0.15249000],
            [0.66666667, 0.33333333, 0.48582333],
            [0.00000000, 0.00000000, 0.65249000],
            [0.66666667, 0.33333333, 0.98582333],
            [0.33333333, 0.66666667, 0.31915667],
            [0.30570000, 0.00000000, 0.25000000],
            [0.63903333, 0.66666667, 0.91666667],
            [0.97236667, 0.33333333, 0.58333333],
            [0.02763333, 0.66666667, 0.41666667],
            [0.36096667, 0.33333333, 0.08333333],
            [0.69430000, 0.00000000, 0.75000000],
        ],
    )
    numbers = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1])
    magmoms = np.array(
        [
            [-1.00000000, 0.00000000, 0.00000000],
            [-1.00000000, 0.00000000, 0.00000000],
            [-1.00000000, 0.00000000, 0.00000000],
            [-1.00000000, 0.00000000, 0.00000000],
            [-1.00000000, 0.00000000, 0.00000000],
            [-1.00000000, 0.00000000, 0.00000000],
            [1.00000000, 0.00000000, 0.00000000],
            [1.00000000, 0.00000000, 0.00000000],
            [1.00000000, 0.00000000, 0.00000000],
            [1.00000000, 0.00000000, 0.00000000],
            [1.00000000, 0.00000000, 0.00000000],
            [1.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 94
    assert dataset.uni_number == uni_number
    assert dataset.hall_number == 90
    assert dataset.rotations.shape[0] == 12
    # Original hP setting with 18 atoms are converted to mS
    # with 12 (= 18 / 3 * 2) atoms
    assert dataset.n_std_atoms == 12

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_type4():
    # MAGNDATA: 0.651_Er3Cu4Sn4.mcif
    # _space_group_magn.number_BNS  12.63
    lattice = np.array(
        [
            [16.08310000, 0.00000000, 0.00000000],
            [0.00000000, 4.38870000, 0.00000000],
            [-5.97205829, 0.00000000, 12.38135828],
        ],
    )
    positions = np.array(
        [
            [0.00000000, 0.00000000, 0.25000000],
            [0.50000000, 0.50000000, 0.25000000],
            [0.00000000, 0.00000000, 0.75000000],
            [0.50000000, 0.50000000, 0.75000000],
            [0.12900000, 0.00000000, 0.05850000],
            [0.62900000, 0.50000000, 0.05850000],
            [0.12900000, 0.00000000, 0.55850000],
            [0.62900000, 0.50000000, 0.55850000],
            [0.87100000, 0.00000000, 0.44150000],
            [0.37100000, 0.50000000, 0.44150000],
            [0.87100000, 0.00000000, 0.94150000],
            [0.37100000, 0.50000000, 0.94150000],
        ],
    )
    numbers = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    magmoms = np.array(
        [
            [0.00000000, 8.86000000, 0.00000000],
            [0.00000000, 8.86000000, 0.00000000],
            [-0.00000000, -8.86000000, 0.00000000],
            [-0.00000000, -8.86000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 70
    assert dataset.uni_number == uni_number
    assert dataset.hall_number == 63
    assert dataset.msg_type == 4

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_nonstandard_setting():
    # MAGNDATA: 0.131_Mn\(N\(CN2\)\)2.mcif
    # BNS: 58.398
    lattice = np.array(
        [
            [6.10960000, 0.00000000, 0.00000000],
            [0.00000000, 7.25550000, 0.00000000],
            [0.00000000, 0.00000000, 7.57080000],
        ],
    )
    positions = np.array(
        [
            [0.00000000, 0.00000000, 0.00000000],
            [0.50000000, 0.50000000, 0.50000000],
            [0.27320000, 0.85790000, 0.35200000],
            [0.22680000, 0.35790000, 0.14800000],
            [0.72680000, 0.14210000, 0.64800000],
            [0.77320000, 0.64210000, 0.85200000],
            [0.77320000, 0.64210000, 0.14800000],
            [0.72680000, 0.14210000, 0.35200000],
            [0.22680000, 0.35790000, 0.85200000],
            [0.27320000, 0.85790000, 0.64800000],
        ],
    )
    numbers = np.array([0, 0, 1, 1, 1, 1, 1, 1, 1, 1])
    magmoms = np.array(
        [
            [5.01000000, 0.00000000, 0.00000000],
            [-5.01000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 496
    assert dataset.uni_number == uni_number
    assert dataset.msg_type == 3

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_nonstandard_setting2():
    # MAGNDATA: 0.129_Cu3Mo2O9.mcif
    # _space_group_magn.number_BNS  19.27
    lattice = np.array(
        [
            [7.64760000, 0.00000000, 0.00000000],
            [0.00000000, 6.88550000, 0.00000000],
            [0.00000000, 0.00000000, 14.60580000],
        ],
    )
    positions = np.array(
        [
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.50000000, 0.00000000],
            [0.50000000, 0.50000000, 0.50000000],
            [0.50000000, 0.00000000, 0.50000000],
            [0.33860000, 0.25000000, 0.64260000],
            [0.66140000, 0.75000000, 0.35740000],
            [0.83860000, 0.25000000, 0.85740000],
            [0.16140000, 0.75000000, 0.14260000],
            [0.20550000, 0.25000000, 0.43720000],
            [0.79450000, 0.75000000, 0.56280000],
            [0.70550000, 0.25000000, 0.06280000],
            [0.29450000, 0.75000000, 0.93720000],
        ],
    )
    numbers = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    magmoms = np.array(
        [
            [0.70000000, 0.00000000, 0.70000000],
            [-0.70000000, -0.00000000, -0.70000000],
            [-0.70000000, 0.00000000, 0.70000000],
            [0.70000000, -0.00000000, -0.70000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.70000000, 0.00000000, 0.70000000],
            [-0.70000000, -0.00000000, -0.70000000],
            [-0.70000000, 0.00000000, 0.70000000],
            [0.70000000, -0.00000000, -0.70000000],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 125
    assert dataset.uni_number == uni_number

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_nonstandard_setting3():
    lattice = np.array(
        [
            [19.27760000, 0.00000000, 0.00000000],
            [0.00000000, 9.24090000, 0.00000000],
            [0.00000000, 0.00000000, 5.46760000],
        ],
    )
    positions = np.array(
        [
            [0.12280000, 0.34560000, 0.35920000],
            [0.37720000, 0.65440000, 0.85920000],
            [0.37720000, 0.84560000, 0.35920000],
            [0.12280000, 0.15440000, 0.85920000],
            [0.62280000, 0.15440000, 0.64080000],
            [0.87720000, 0.84560000, 0.14080000],
            [0.87720000, 0.65440000, 0.64080000],
            [0.62280000, 0.34560000, 0.14080000],
            [0.37770000, 0.48180000, 0.34870000],
            [0.12230000, 0.51820000, 0.84870000],
            [0.12230000, 0.98180000, 0.34870000],
            [0.37770000, 0.01820000, 0.84870000],
            [0.87770000, 0.01820000, 0.65130000],
            [0.62230000, 0.98180000, 0.15130000],
            [0.62230000, 0.51820000, 0.65130000],
            [0.87770000, 0.48180000, 0.15130000],
        ],
    )
    numbers = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    magmoms = np.array(
        [
            [4.05000000, 0.00000000, 0.10000000],
            [-4.05000000, 0.00000000, 0.10000000],
            [4.05000000, -0.00000000, -0.10000000],
            [-4.05000000, -0.00000000, -0.10000000],
            [-4.05000000, 0.00000000, 0.10000000],
            [4.05000000, 0.00000000, 0.10000000],
            [-4.05000000, -0.00000000, -0.10000000],
            [4.05000000, -0.00000000, -0.10000000],
            [4.05000000, 0.00000000, 0.10000000],
            [-4.05000000, 0.00000000, 0.10000000],
            [4.05000000, -0.00000000, -0.10000000],
            [-4.05000000, -0.00000000, -0.10000000],
            [-4.05000000, 0.00000000, 0.10000000],
            [4.05000000, 0.00000000, 0.10000000],
            [-4.05000000, -0.00000000, -0.10000000],
            [4.05000000, -0.00000000, -0.10000000],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 533
    assert dataset.uni_number == uni_number

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_nonstandard_type4():
    # MAGNDATA: 1.14_Ho2BaNiO5.mcif
    # Non-standard centering
    lattice = np.array(
        [
            [7.50910000, 0.00000000, 0.00000000],
            [0.00000000, 5.73190000, 0.00000000],
            [0.00000000, 0.00000000, 22.54300000],
        ],
    )
    positions = np.array(
        [
            [0.25000000, 0.00000000, 0.10125000],
            [0.50000000, 0.50000000, 0.85125000],
            [0.75000000, 0.00000000, 0.60125000],
            [0.00000000, 0.50000000, 0.35125000],
            [0.75000000, 0.00000000, 0.10125000],
            [0.00000000, 0.50000000, 0.85125000],
            [0.50000000, 0.50000000, 0.35125000],
            [0.25000000, 0.00000000, 0.60125000],
            [0.75000000, 0.00000000, 0.39875000],
            [0.50000000, 0.50000000, 0.64875000],
            [0.25000000, 0.00000000, 0.89875000],
            [0.00000000, 0.50000000, 0.14875000],
            [0.25000000, 0.00000000, 0.39875000],
            [0.00000000, 0.50000000, 0.64875000],
            [0.50000000, 0.50000000, 0.14875000],
            [0.75000000, 0.00000000, 0.89875000],
            [0.00000000, 0.00000000, 0.00000000],
            [0.25000000, 0.50000000, 0.75000000],
            [0.50000000, 0.00000000, 0.50000000],
            [0.75000000, 0.50000000, 0.25000000],
            [0.50000000, 0.00000000, 0.00000000],
            [0.75000000, 0.50000000, 0.75000000],
            [0.25000000, 0.50000000, 0.25000000],
            [0.00000000, 0.00000000, 0.50000000],
        ],
    )
    numbers = np.array(
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1],
    )
    magmoms = np.array(
        [
            [0.12000000, 0.00000000, 9.06000000],
            [0.12000000, 0.00000000, 9.06000000],
            [0.12000000, 0.00000000, 9.06000000],
            [0.12000000, 0.00000000, 9.06000000],
            [-0.12000000, -0.00000000, -9.06000000],
            [-0.12000000, -0.00000000, -9.06000000],
            [-0.12000000, -0.00000000, -9.06000000],
            [-0.12000000, -0.00000000, -9.06000000],
            [-0.12000000, -0.00000000, -9.06000000],
            [-0.12000000, -0.00000000, -9.06000000],
            [-0.12000000, -0.00000000, -9.06000000],
            [-0.12000000, -0.00000000, -9.06000000],
            [0.12000000, 0.00000000, 9.06000000],
            [0.12000000, 0.00000000, 9.06000000],
            [0.12000000, 0.00000000, 9.06000000],
            [0.12000000, 0.00000000, 9.06000000],
            [0.58000000, -0.00000000, -1.26000000],
            [0.58000000, -0.00000000, -1.26000000],
            [0.58000000, -0.00000000, -1.26000000],
            [0.58000000, -0.00000000, -1.26000000],
            [-0.58000000, 0.00000000, 1.26000000],
            [-0.58000000, 0.00000000, 1.26000000],
            [-0.58000000, 0.00000000, 1.26000000],
            [-0.58000000, 0.00000000, 1.26000000],
        ],
    )

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    uni_number = 97
    assert dataset.uni_number == uni_number

    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


def test_std_rotation():
    # Cmce
    rigid_rotation = np.array(
        [
            [1 / np.sqrt(2), -1 / np.sqrt(2), 0],
            [1 / np.sqrt(2), 1 / np.sqrt(2), 0],
            [0, 0, 1],
        ],
    )
    a = 7.17851431
    b = 3.99943947
    c = 8.57154746
    lattice = np.diag([a, b, c]) @ rigid_rotation.T
    positions = [
        [0.0, 0.84688439, 0.1203133],
        [0.0, 0.65311561, 0.6203133],
        [0.0, 0.34688439, 0.3796867],
        [0.0, 0.15311561, 0.8796867],
        [0.5, 0.34688439, 0.1203133],
        [0.5, 0.15311561, 0.6203133],
        [0.5, 0.84688439, 0.3796867],
        [0.5, 0.65311561, 0.8796867],
    ]
    numbers = [
        35,
    ] * len(positions)
    dataset_sg = get_symmetry_dataset((lattice, positions, numbers))
    assert np.allclose(dataset_sg.std_lattice, np.diag([a, b, c]))
    assert np.allclose(dataset_sg.transformation_matrix, np.eye(3))
    assert np.allclose(dataset_sg.std_rotation_matrix, rigid_rotation.T)

    magmoms = [1.0] * len(positions)
    dataset_msg = get_symmetry_dataset((lattice, positions, numbers, magmoms))
    assert np.allclose(dataset_msg.std_lattice, np.diag([a, b, c]))
    assert np.allclose(dataset_msg.transformation_matrix, np.eye(3))
    assert np.allclose(dataset_msg.std_rotation_matrix, rigid_rotation.T)


def _check_std_rotation(dataset, lattice, magmoms):
    """std_rotation_matrix is a proper rotation applied to lattice and tensors."""
    rotation = dataset.std_rotation_matrix
    np.testing.assert_allclose(rotation @ rotation.T, np.eye(3), atol=1e-12)
    np.testing.assert_allclose(np.linalg.det(rotation), 1, atol=1e-12)
    std_lattice = (
        rotation @ np.transpose(lattice) @ np.linalg.inv(dataset.transformation_matrix)
    ).T
    np.testing.assert_allclose(dataset.std_lattice, std_lattice, atol=1e-12)
    np.testing.assert_allclose(
        np.linalg.norm(dataset.std_tensors, axis=1),
        np.linalg.norm(magmoms, axis=1),
        atol=1e-12,
    )


def test_magnetic_std_rotation():
    """Standardize the Cartesian frame of a rotated Pmmm 1a cell (#641)."""
    rigid_rotation = np.array([[1, 0, 0], [0, 3 / 5, -4 / 5], [0, 4 / 5, 3 / 5]])
    std_lattice = np.diag([3.0, 4.0, 5.0])
    lattice = std_lattice @ rigid_rotation.T
    magmoms = np.array([[0.0, 0.0, 1.0]]) @ rigid_rotation.T
    dataset = get_magnetic_symmetry_dataset((lattice, [[0, 0, 0]], [1], magmoms))

    assert dataset.hall_number == 227
    assert dataset.msg_type == 3
    assert dataset.n_operations == 8
    assert dataset.n_std_atoms == 1
    np.testing.assert_allclose(dataset.transformation_matrix, np.eye(3), atol=1e-12)
    np.testing.assert_allclose(dataset.origin_shift, [0, 0, 0], atol=1e-12)
    np.testing.assert_allclose(dataset.std_lattice, std_lattice, atol=1e-12, rtol=0)
    np.testing.assert_allclose(
        dataset.std_rotation_matrix, rigid_rotation.T, atol=1e-12, rtol=0
    )
    np.testing.assert_allclose(dataset.std_tensors, [[0, 0, 1]], atol=1e-12, rtol=0)
    _check_std_rotation(dataset, lattice, magmoms)


def test_magnetic_std_rotation_with_basis_change():
    """Rotation stays orthogonal when the UNI setting permutes the axes."""
    lattice = np.diag([3.0, 4.0, 5.0])
    magmoms = np.array([[1.0, 0.0, 0.0]])
    dataset = get_magnetic_symmetry_dataset((lattice, [[0, 0, 0]], [1], magmoms))

    assert dataset.hall_number == 227
    assert dataset.msg_type == 3
    assert not np.allclose(dataset.transformation_matrix, np.eye(3))
    # a_std, b_std, c_std are the input b, c, a up to sign
    np.testing.assert_allclose(
        np.abs(dataset.transformation_matrix),
        [[0, 1, 0], [0, 0, 1], [1, 0, 0]],
        atol=1e-12,
    )
    np.testing.assert_allclose(
        dataset.std_lattice, np.diag([4.0, 5.0, 3.0]), atol=1e-12
    )
    np.testing.assert_allclose(dataset.std_tensors, [[0, 0, 1]], atol=1e-12)
    _check_std_rotation(dataset, lattice, magmoms)


@pytest.mark.parametrize("distortion", [0, 1e-4])
@pytest.mark.parametrize("axis", [0, 1, 2])
@pytest.mark.parametrize("rotated", [False, True])
def test_magnetic_std_rotation_orientation(rotated, axis, distortion):
    """Idealization aligns axes without scaling or shearing the rotation."""
    rigid_rotation = np.array([[1, 0, 0], [0, 3 / 5, -4 / 5], [0, 4 / 5, 3 / 5]])
    if not rotated:
        rigid_rotation = np.eye(3)
    std_lattice = np.diag([3.0, 4.0, 5.0])
    strain = distortion * np.array([[1, 2, -1], [2, -1, 1], [-1, 1, 2]])
    lattice = std_lattice @ (np.eye(3) + strain) @ rigid_rotation.T
    magmom = np.eye(3)[axis]
    magmoms = np.array([magmom]) @ rigid_rotation.T
    dataset = get_magnetic_symmetry_dataset(
        (lattice, [[0, 0, 0]], [1], magmoms), symprec=1e-2
    )

    assert dataset.hall_number == 227
    assert dataset.msg_type == 3
    _check_std_rotation(dataset, lattice, magmoms)

    # The UNI setting is a signed permutation of the input axes, so the
    # standardized axes and moment follow it.
    tmat = dataset.transformation_matrix
    atol = 1e-12 if distortion == 0 else 10 * distortion
    np.testing.assert_allclose(
        dataset.std_rotation_matrix, tmat @ rigid_rotation.T, atol=atol
    )
    np.testing.assert_allclose(
        dataset.std_lattice, tmat @ std_lattice @ tmat.T, atol=atol * 5
    )
    np.testing.assert_allclose(dataset.std_tensors, [tmat @ magmom], atol=atol)


@pytest.mark.parametrize("swap_ab", [False, True])
def test_magnetic_std_axis_order(swap_ab):
    """The axes of C222 are chosen with |a| <= |b| as for get_symmetry_dataset.

    Type-I 21.38 C222 (#659). The magnetic order does not distinguish a and b,
    so the choice is left to the lattice as for the space group C222.
    """
    lattice = np.diag([6.0, 8.0, 11.0])
    positions = np.array(
        [
            [0.783025, 0.010147, 0.414441],
            [0.283025, 0.510147, 0.414441],
            [0.216975, 0.989853, 0.414441],
            [0.716975, 0.489853, 0.414441],
            [0.216975, 0.010147, 0.585559],
            [0.716975, 0.510147, 0.585559],
            [0.783025, 0.989853, 0.585559],
            [0.283025, 0.489853, 0.585559],
        ]
    )
    numbers = [26] * len(positions)
    magmoms = np.array(
        [
            [0.5, 0.3, 0.4],
            [0.5, 0.3, 0.4],
            [-0.5, -0.3, 0.4],
            [-0.5, -0.3, 0.4],
            [-0.5, 0.3, -0.4],
            [-0.5, 0.3, -0.4],
            [0.5, -0.3, -0.4],
            [0.5, -0.3, -0.4],
        ]
    )
    if swap_ab:
        # (a', b', c') = (b, a, -c), a right-handed basis of the same crystal
        tmat = np.array([[0, 1, 0], [1, 0, 0], [0, 0, -1]])
        lattice = tmat.T @ lattice
        positions = positions @ np.linalg.inv(tmat).T

    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))
    dataset_sg = get_symmetry_dataset((lattice, positions, numbers))

    assert dataset.uni_number == 136
    assert dataset.msg_type == 1
    assert dataset_sg.number == 21
    np.testing.assert_allclose(
        dataset_sg.std_lattice, np.diag([6.0, 8.0, 11.0]), atol=1e-12
    )
    np.testing.assert_allclose(dataset.std_lattice, dataset_sg.std_lattice, atol=1e-12)
    _check_std_rotation(dataset, lattice, magmoms)


def test_primitive_lattice():
    # https://github.com/spglib/spglib/issues/370
    lattice = np.array(
        [
            [10.6949, 0, 0],
            [0, 6.2875, 0],
            [0, 0, 5.056],
        ],
    )
    positions = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.5, 0.0, 0.5],
            [0.5, 0.5, 0.5],
            [0.0, 0.5, 0.0],
        ],
    )
    numbers = [0, 0, 0, 0]
    magmoms = np.array(
        [
            [3.0, 0.4, 0.0],
            [-3.0, -0.4, 0.0],
            [-3.0, 0.4, 0.0],
            [3.0, -0.4, 0.0],
        ],
    )
    primitive_lattice1 = get_magnetic_symmetry_dataset(
        (lattice, positions, numbers, magmoms),
    ).primitive_lattice
    primitive_lattice2 = get_magnetic_symmetry(
        (lattice, positions, numbers, magmoms),
    )["primitive_lattice"]
    assert np.allclose(primitive_lattice1, primitive_lattice2)


def test_better_choice_of_orientation():
    """Check standardized cell is recovered by tmat and origin shift.

    This test also examines the nice orientation of the standardized cell.

    """
    a = 5.6903014761756712
    lattice = np.diag([a, a, a])
    positions = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.0, 0.5, 0.5],
            [0.5, 0.0, 0.5],
            [0.5, 0.5, 0.0],
            [0.5, 0.5, 0.5],
            [0.5, 0.0, 0.0],
            [0.0, 0.5, 0.0],
            [0.0, 0.0, 0.5],
        ]
    )
    shift = [0.1, 0.2, 0.3]
    positions += shift
    numbers = np.array([1, 1, 1, 1, 2, 2, 2, 2])
    magmoms = np.array([1, 1, 1, 1, -1, -1, -1, -1])
    dataset = get_magnetic_symmetry_dataset((lattice, positions, numbers, magmoms))

    tmat = dataset.transformation_matrix
    origin_shift = dataset.origin_shift
    std_lattice = np.linalg.inv(tmat).T @ lattice
    std_positions = positions @ tmat.T + origin_shift
    std_positions -= np.rint(std_positions)
    std_positions += np.where(std_positions < -1e-8, 1, 0)

    # _show_structure(
    #     dataset.std_lattice,
    #     dataset.std_positions,
    #     dataset.std_types,
    #     dataset.std_tensors,
    # )
    # _show_structure(std_lattice, std_positions, numbers, magmoms)

    np.testing.assert_allclose(std_lattice, dataset.std_lattice)
    indices = []
    for pos in std_positions:
        diff = dataset.std_positions - pos
        diff -= np.rint(diff)
        dist = np.linalg.norm(diff, axis=1)
        indices.append(np.where(dist < 1e-8)[0][0])
    np.testing.assert_array_equal(numbers, dataset.std_types[indices])
    np.testing.assert_allclose(magmoms, dataset.std_tensors[indices])

    # check orientation
    np.testing.assert_allclose(std_lattice, lattice)


# def _show_structure(
#     lattice: NDArray, positions: NDArray, types: NDArray, magmoms: NDArray
# ):
#     print("")
#     for axis, v in zip(("a", "b", "c"), lattice):
#         print(f"{axis}: {v[0]:12.8f} {v[1]:12.8f} {v[2]:12.8f}")
#     print()
#     for n, pos, mom in zip(types, positions, magmoms):
#         print(f"{n}: {pos[0]:12.8f} {pos[1]:12.8f} {pos[2]:12.8f} {mom:12.8f}")


@pytest.mark.parametrize("rotated", [False, True])
def test_magnetic_dataset_oblique_primitive_ni(rotated):
    """Changing the primitive basis does not change ferromagnetic Ni's MSG."""
    lattice = np.array([[0.0, 2, 2], [2, 0, 2], [2, 2, 0]])
    basis_change = np.array([[1, 0, 2], [0, 1, 0], [0, 0, 1]])
    rigid_rotation = np.array([[1, 0, 0], [0, 3 / 5, -4 / 5], [0, 4 / 5, 3 / 5]])
    if not rotated:
        rigid_rotation = np.eye(3)
    lattice = basis_change @ lattice @ rigid_rotation.T
    magmoms = np.array([[0.0, 0, 1]]) @ rigid_rotation.T
    cell = (lattice, [[0, 0, 0]], [28], magmoms)
    symmetry = get_magnetic_symmetry(cell)
    assert len(symmetry["rotations"]) == 16

    dataset = get_magnetic_symmetry_dataset(cell)
    assert dataset.uni_number == 1197  # I4/mm'm', BNS 139.537
    assert dataset.msg_type == 3
    assert dataset.n_operations == 16
    _check_magnetic_spacegroup_type(dataset, lattice, 1197)
    rotation = dataset.std_rotation_matrix
    np.testing.assert_allclose(rotation @ rotation.T, np.eye(3), atol=1e-12)
    np.testing.assert_allclose(np.linalg.det(rotation), 1, atol=1e-12)
    np.testing.assert_allclose(
        dataset.std_lattice,
        (rotation @ lattice.T @ np.linalg.inv(dataset.transformation_matrix)).T,
        atol=1e-12,
    )
    np.testing.assert_allclose(
        dataset.std_tensors,
        np.tile(magmoms @ rotation.T, (dataset.n_std_atoms, 1)),
        atol=1e-12,
    )


@pytest.mark.parametrize("collinear, uni_number", [(False, 69), (True, 65)])
def test_magnetic_dataset_ase_ni311_surface(collinear, uni_number):
    """Identify the oblique cell produced by ASE's general surface builder."""
    # surface(bulk("Ni", "fcc", a=3.52), (3, 1, 1), 3,
    #         vacuum=10, periodic=True), with moments along the surface normal.
    lattice = np.array(
        [
            [6.585317000722137, 0, 0],
            [1.4111393572976008, 2.0503379512377258, 0],
            [0, 0, 21.615086766448755],
        ]
    )
    positions = np.array(
        [
            [0, 0, 0.4626398268973013],
            [0.631578947368421, 0.05263157894736842, 0.5],
            [0.26315789473684215, 0.10526315789473684, 0.5373601731026987],
        ]
    )
    magmoms = np.ones(3) if collinear else np.tile([0.0, 0, 1], (3, 1))
    dataset = get_magnetic_symmetry_dataset((lattice, positions, [28] * 3, magmoms))
    assert dataset.uni_number == uni_number
    assert dataset.n_operations == 4
    _check_magnetic_spacegroup_type(dataset, lattice, uni_number)


@pytest.mark.parametrize("to_type", [int, np.bool_])
def test_magnetic_dataset_is_axial_types(to_type):
    """Accept the same types of is_axial as get_magnetic_symmetry."""
    cell = (np.eye(3), [[0, 0, 0]], [1], [[0.0, 0, 1]])
    for is_axial, bns_number in [(True, "123.345"), (False, "123.341")]:
        dataset = get_magnetic_symmetry_dataset(cell, is_axial=to_type(is_axial))
        assert dataset is not None
        msg_type = get_magnetic_spacegroup_type(dataset.uni_number)
        assert msg_type.bns_number == bns_number
