import nexusformat.nexus as nx
from dataclasses import dataclass, field
from typing import List
@dataclass
class Detector:
    x0: float
    y0: float
    x_position: float
    y_postion: float
    z_postion: float
    x_offset: float = 0
    y_offset: float = 0
    z_offset: float = 0
    size: List[int] = field(default_factory=[128, 128])
    x_pixel_size = file



@dataclass
class Collimator:
    length

