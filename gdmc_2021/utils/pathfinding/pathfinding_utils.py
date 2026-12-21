from math import sqrt
import numpy as np
import heapq
from collections import defaultdict
from functools import lru_cache

from config import Config
from utils import blockUtils

from http_utils.worldLoader import WorldSlice


@lru_cache(maxsize=None)
def distance(n1, n2):
    """
    Calculates the distance between points
    :param n1: One node
    :param n2: Other node
    :return: distance
    """
    return sqrt((n1[0] - n2[0]) ** 2 + (n1[1] - n2[1]) ** 2)


def create_graph_from_coordinates(coordinates: list[(int, int)]) -> dict:
    """
    Takes a list of MC world coordinates and creates and returns an adjacency list
    :param coordinates: List of MC world coordinates. Strongly connected.
    :return:
    """
    print("Generating graph from {} coordinates...".format(len(coordinates)))
    n = len(coordinates)
    graph = defaultdict(dict)
    # Need to do the list for each coordinate
    for i in range(n):
        for neighbour in range(n):
            if neighbour == i:
                continue
            # Find the distance between neighbours
            # always make call with lowest indexed first for caching
            p = sorted([i, neighbour])
            graph[i][neighbour] = distance(coordinates[p[0]], coordinates[p[1]])

    return graph


def create_mst_from_graph(graph: dict, start: int = 0):
    """
    Function that takes an adjacency list and creates an MST.
    Implemented with this resource https://bradfieldcs.com/algos/graphs/prims-spanning-tree-algorithm/
    :param graph:
    :param start:
    :return:
    """
    print("Creating MST from graph...")
    mst = defaultdict(set)
    if start not in graph:
        # Fewer than two nodes, so there is nothing to connect
        return mst
    visited = {start}
    edges = [(cost, start, to) for to, cost in graph[start].items()]
    heapq.heapify(edges)
    while edges:
        cost, frm, to = heapq.heappop(edges)
        if to not in visited:
            visited.add(to)
            mst[frm].add(to)
            for to_next, cost in graph[to].items():
                if to_next not in visited:
                    heapq.heappush(edges, (cost, to, to_next))
    return mst


def intersects(x_, z_, rects):
    # TODO: if the x,z point lies within any of the rects, return True, otherwise False
    # Each element in rects is of form (xStart, zStart, xLen, zLen)
    for rect in rects:
        # if (x_, z_) is within the bound [xStart -> xStart + xLen) and [zStart -> zStart + zLen) then it intersects
        xStart, xEnd = rect[0], rect[0] + rect[2]
        zStart, zEnd = rect[1], rect[1] + rect[3]
        if xStart <= x_ < xEnd and zStart <= z_ < zEnd:
            return True
    return False


def determine_legal_actions(world_slice: 'WorldSlice', building_lots: list, heightmap: np.array = None) -> np.array:
    """
    Works out which of the eight moves a player can make from each column of the build area: the move has to stay in
    the build area, stay off building lots and climb or drop at most one block.
    Done with whole-array numpy operations, one per move, instead of a Python loop over every column.
    :param world_slice: used for its MOTION_BLOCKING_NO_LEAVES heightmap if heightmap isn't given
    :param building_lots: (x start, z start, x length, z length) of each lot, in world coordinates
    :param heightmap: heightmap of the build area, indexed with local coordinates
    :return: array of the same shape as the heightmap, holding a Movements bitmask of the legal moves from each column
    """
    if heightmap is None:
        heightmap = world_slice.heightmaps["MOTION_BLOCKING_NO_LEAVES"]
    size_x, size_z = heightmap.shape
    origin_x, origin_z = Config().build_area_origin
    # build area in local coordinates, end exclusive
    area_x0, area_z0 = Config().build_area_rect[0] - origin_x, Config().build_area_rect[1] - origin_z
    area_x1, area_z1 = Config().build_area_rect[2] - origin_x, Config().build_area_rect[3] - origin_z

    # Which columns are on a building lot. Every move ends at most one block outside the heightmap, so the mask
    # covers the heightmap plus a one block border, and is indexed with local coordinates + 1.
    on_lot = np.zeros((size_x + 2, size_z + 2), dtype=bool)
    for lot_x, lot_z, lot_len_x, lot_len_z in building_lots:
        x0 = max(lot_x - origin_x + 1, 0)
        z0 = max(lot_z - origin_z + 1, 0)
        x1 = min(lot_x + lot_len_x - origin_x + 1, size_x + 2)
        z1 = min(lot_z + lot_len_z - origin_z + 1, size_z + 2)
        if x0 < x1 and z0 < z1:
            on_lot[x0:x1, z0:z1] = True

    xs, zs = np.meshgrid(np.arange(size_x), np.arange(size_z), indexing="ij")
    legal_actions = np.zeros_like(heightmap)
    for action in blockUtils.EIGHT_DIRECTIONAL:
        to_x, to_z = xs + action[0], zs + action[1]
        legal = (to_x >= area_x0) & (to_z >= area_z0) & (to_x < area_x1) & (to_z < area_z1)
        legal &= ~on_lot[to_x + 1, to_z + 1]
        # Like heightAt, a destination off the heightmap takes the height at the nearest edge
        to_height = heightmap[np.clip(to_x, 0, size_x - 1), np.clip(to_z, 0, size_z - 1)]
        legal &= np.abs(to_height - heightmap) <= 1
        legal_actions[legal] |= blockUtils.Movements.bitmaskFromDirections([action])
    return legal_actions


def graph_node_for_building_plot(plot_rect: (int, int, int, int), entrance_facing: 'blockUtils.Direction'):
    """
    Accepts a rectangular building lot, and the direction the entrance faces. Returns an (x,z) coordinate to use for
    pathfinding and road generation.
    :param plot_rect: (minx, minz, lenx, lenz)
    :param entrance_facing: Cardinal direction that the entrance faces
    :return: (x,z) coordinate of where to build the road for this plot
    """
    Dir = blockUtils.Direction
    x, z, len_x, len_z = plot_rect
    if entrance_facing == Dir.EAST:
        block = x + len_x, z + int(0.5 * len_z)
    elif entrance_facing == Dir.SOUTH:
        block = x + int(0.5 * len_x), z + len_z
    elif entrance_facing == Dir.WEST:
        block = x, z + int(0.5 * len_z)
    else:  # NORTH
        block = x + int(0.5 * len_x), z

    return block[0] + blockUtils.CARDINAL[entrance_facing.value][0], block[1] + blockUtils.CARDINAL[entrance_facing.value][1]
