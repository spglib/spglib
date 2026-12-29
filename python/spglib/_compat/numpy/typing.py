from typing import TypeAlias, TypeVar

import numpy as np

ST = TypeVar("ST", bound=np.generic)

# TODO: Change these to numpy's type-hints once we require 2.6
Array0D: TypeAlias = np.ndarray[tuple[()], np.dtype[ST]]
Array1D: TypeAlias = np.ndarray[tuple[int], np.dtype[ST]]
Array2D: TypeAlias = np.ndarray[tuple[int, int], np.dtype[ST]]
Array3D: TypeAlias = np.ndarray[tuple[int, int, int], np.dtype[ST]]
Array4D: TypeAlias = np.ndarray[tuple[int, int, int, int], np.dtype[ST]]
Array5D: TypeAlias = np.ndarray[tuple[int, int, int, int, int], np.dtype[ST]]
