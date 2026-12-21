import unittest

import numpy as np

from http_utils import mapUtils


class FakeForestSlice:
    """
    A 3x3 world slice with grass at y=63 and a single tree trunk at local (1, 1) from y=64 to y=67.
    """

    def __init__(self):
        self.rect = (100, 200, 3, 3)
        heightmap = np.full((3, 3), 64)
        heightmap[1, 1] = 68
        self.heightmaps = {"MOTION_BLOCKING_NO_LEAVES": heightmap}

    def getBlockAt(self, block_pos):
        x, y, z = block_pos
        if (x, z) == (101, 201) and 64 <= y <= 67:
            return "minecraft:oak_log"
        return "minecraft:grass_block"


class TestCalcGoodHeightmap(unittest.TestCase):

    def test_ignores_tree_trunks(self):
        np.testing.assert_array_equal(np.full((3, 3), 64), mapUtils.calcGoodHeightmap(FakeForestSlice()))

    def test_leaves_world_slice_heightmap_alone(self):
        world_slice = FakeForestSlice()
        mapUtils.calcGoodHeightmap(world_slice)
        self.assertEqual(68, world_slice.heightmaps["MOTION_BLOCKING_NO_LEAVES"][1, 1])


if __name__ == '__main__':
    unittest.main()
