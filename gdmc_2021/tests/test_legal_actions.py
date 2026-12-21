import unittest

import numpy as np

from config import Config
from tests.helpers import FakeWorldSlice, set_build_area
from utils.blockUtils import EIGHT_DIRECTIONAL, Movements, heightAt
from utils.pathfinding.pathfinding_utils import determine_legal_actions, intersects


class TestIntersects(unittest.TestCase):

    def test_intersects(self):
        # This rect represents a 10x10 rectangle with corner at (x,z) == (20, 30)
        rects = [(20, 30, 10, 10)]
        intersect_points = [(20, 30), (29, 39), (20, 39), (29, 30), (25, 35)]
        no_intersect_points = [(19, 29), (30, 40), (25, 25), (15, 35)]
        for point in intersect_points:
            self.assertTrue(intersects(point[0], point[1], rects), point)
        for point in no_intersect_points:
            self.assertFalse(intersects(point[0], point[1], rects), point)


class TestLegalActions(unittest.TestCase):

    def setUp(self) -> None:
        # Not at the origin, to check world and local coordinates aren't mixed up
        set_build_area(100, 200, 10, 10)
        self.heightmap = np.full((10, 10), 64)

    def actions_at(self, local_x, local_z, plots=()):
        legal_actions = determine_legal_actions(FakeWorldSlice(self.heightmap), list(plots))
        return sorted(tuple(d) for d in Movements.directionsFromBitmask(legal_actions[local_x][local_z]))

    def test_open_ground_allows_all_eight_directions(self):
        self.assertEqual(sorted(tuple(d) for d in EIGHT_DIRECTIONAL), self.actions_at(5, 5))

    def test_cannot_leave_build_area(self):
        self.assertEqual(sorted([(1, 0), (0, 1), (1, 1)]), self.actions_at(0, 0))
        self.assertEqual(sorted([(-1, 0), (0, -1), (-1, -1)]), self.actions_at(9, 9))

    def test_can_climb_one_block(self):
        self.heightmap[6, :] = 65
        self.assertIn((1, 0), self.actions_at(5, 5))

    def test_cannot_climb_two_blocks(self):
        self.heightmap[6, :] = 66
        self.assertNotIn((1, 0), self.actions_at(5, 5))
        self.assertIn((-1, 0), self.actions_at(5, 5))

    def test_cannot_enter_plots(self):
        # World coordinates, starting directly east of local (5, 5)
        plot = (106, 205, 3, 3)
        actions = self.actions_at(5, 5, plots=[plot])
        self.assertNotIn((1, 0), actions)
        self.assertIn((-1, 0), actions)

    def test_heightmap_argument_overrides_world_slice(self):
        cliff = np.full((10, 10), 64)
        cliff[6, :] = 70
        legal_actions = determine_legal_actions(FakeWorldSlice(self.heightmap), [], heightmap=cliff)
        self.assertNotIn((1, 0), [tuple(d) for d in Movements.directionsFromBitmask(legal_actions[5][5])])


def reference_legal_actions(heightmap, building_lots):
    """
    determine_legal_actions written as a plain loop over every column and move, to check the numpy version against.
    """
    origin_x, origin_z = Config().build_area_origin
    x_from, z_from, x_to, z_to = Config().build_area_rect
    legal_actions = np.zeros_like(heightmap)
    for x in range(heightmap.shape[0]):
        for z in range(heightmap.shape[1]):
            world_x, world_z = x + origin_x, z + origin_z
            for action in EIGHT_DIRECTIONAL:
                to_x, to_z = world_x + action[0], world_z + action[1]
                if not (x_from <= to_x < x_to and z_from <= to_z < z_to) or intersects(to_x, to_z, building_lots):
                    continue
                if abs(int(heightAt(to_x, to_z, heightmap)) - int(heightAt(world_x, world_z, heightmap))) <= 1:
                    legal_actions[x][z] |= Movements.bitmaskFromDirections([action])
    return legal_actions


class TestLegalActionsMatchReference(unittest.TestCase):

    def test_random_terrain_and_lots(self):
        rng = np.random.default_rng(7)
        for trial in range(5):
            with self.subTest(trial=trial):
                size_x, size_z = rng.integers(5, 40, size=2)
                set_build_area(300, -150, size_x, size_z)
                heightmap = 64 + rng.integers(-2, 3, size=(size_x, size_z)).cumsum(axis=0) // 2
                # Lots anywhere, including ones hanging over the edge of the build area
                lots = [(300 + int(rng.integers(-5, size_x)), -150 + int(rng.integers(-5, size_z)),
                         int(rng.integers(1, 10)), int(rng.integers(1, 10))) for _ in range(rng.integers(0, 6))]
                np.testing.assert_array_equal(reference_legal_actions(heightmap, lots),
                                              determine_legal_actions(FakeWorldSlice(heightmap), lots))


if __name__ == '__main__':
    unittest.main()
