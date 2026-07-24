"""Small committed generator used to verify the text-to-cad bridge."""

from build123d import Box, Cylinder


def gen_step():
    base = Box(60, 40, 8)
    hole = Cylinder(4, 8)
    return base - hole
