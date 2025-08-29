"""
General-purpose helper library for competitive programming.

Contains 25 helper functions covering:
- I/O parsing
- Math utilities
- Graph algorithms
- Array/string operations
- Geometry calculations
- Data structures
"""

import sys
import math
from typing import List, Tuple, Dict, Set, Optional, Any
from collections import defaultdict, deque, Counter
from itertools import combinations, permutations
from functools import lru_cache
import heapq
import bisect


# ============================================================
# I/O Helpers
# ============================================================

def read_int() -> int:
    """Read a single integer from stdin."""
    return int(input().strip())


def read_ints() -> List[int]:
    """Read a line of space-separated integers from stdin."""
    return list(map(int, input().split()))


def read_multi_test_cases() -> int:
    """
    Read the number of test cases from stdin.
    Useful for problems with multiple test cases.
    
    Returns:
        Number of test cases
    """
    return int(input().strip())


def read_grid(n: int, m: int) -> List[List[str]]:
    """
    Read an n x m grid from stdin.
    
    Args:
        n: Number of rows
        m: Number of columns
        
    Returns:
        2D list representing the grid
    """
    grid = []
    for _ in range(n):
        grid.append(list(input().strip()))
    return grid


def read_graph_edges(n: int, m: int, directed: bool = False, weighted: bool = False) -> Dict[int, List[Tuple[int, int]]]:
    """
    Read graph edges and build adjacency list.
    
    Args:
        n: Number of vertices (1-indexed)
        m: Number of edges
        directed: Whether the graph is directed
        weighted: Whether edges have weights
        
    Returns:
        Adjacency list representation
    """
    graph = defaultdict(list)
    for _ in range(m):
        if weighted:
            u, v, w = map(int, input().split())
            graph[u].append((v, w))
            if not directed:
                graph[v].append((u, w))
        else:
            u, v = map(int, input().split())
            graph[u].append((v, 1))
            if not directed:
                graph[v].append((u, 1))
    return dict(graph)


# ============================================================
# Math Utilities
# ============================================================

def gcd(a: int, b: int) -> int:
    """Calculate greatest common divisor of two numbers."""
    while b:
        a, b = b, a % b
    return a


def lcm(a: int, b: int) -> int:
    """Calculate least common multiple of two numbers."""
    return abs(a * b) // gcd(a, b)


def mod_pow(base: int, exp: int, mod: int) -> int:
    """
    Calculate (base^exp) % mod efficiently.
    
    Args:
        base: Base number
        exp: Exponent
        mod: Modulo value
        
    Returns:
        (base^exp) % mod
    """
    result = 1
    base %= mod
    while exp > 0:
        if exp & 1:
            result = (result * base) % mod
        base = (base * base) % mod
        exp >>= 1
    return result


def is_prime(n: int) -> bool:
    """Check if a number is prime."""
    if n < 2:
        return False
    if n == 2:
        return True
    if n % 2 == 0:
        return False
    for i in range(3, int(n**0.5) + 1, 2):
        if n % i == 0:
            return False
    return True


def prime_factors(n: int) -> List[Tuple[int, int]]:
    """
    Get prime factorization of n.
    
    Returns:
        List of (prime, count) tuples
    """
    factors = []
    d = 2
    while d * d <= n:
        count = 0
        while n % d == 0:
            n //= d
            count += 1
        if count > 0:
            factors.append((d, count))
        d += 1
    if n > 1:
        factors.append((n, 1))
    return factors


def factorial_mod(n: int, mod: int) -> int:
    """Calculate n! % mod."""
    result = 1
    for i in range(2, n + 1):
        result = (result * i) % mod
    return result


def nCr_mod(n: int, r: int, mod: int) -> int:
    """
    Calculate nCr % mod using dynamic programming.
    Works for small values of n and r.
    """
    if r > n or r < 0:
        return 0
    if r == 0 or r == n:
        return 1
    
    # Pascal's triangle approach
    C = [[0] * (r + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(min(i, r) + 1):
            if j == 0 or j == i:
                C[i][j] = 1
            else:
                C[i][j] = (C[i-1][j-1] + C[i-1][j]) % mod
    return C[n][r]


# ============================================================
# Graph Helpers
# ============================================================

def bfs(graph: Dict[int, List[Tuple[int, int]]], start: int) -> Dict[int, int]:
    """
    Breadth-first search from start node.
    
    Returns:
        Dictionary mapping node to distance from start
    """
    distances = {start: 0}
    queue = deque([start])
    
    while queue:
        node = queue.popleft()
        for neighbor, _ in graph.get(node, []):
            if neighbor not in distances:
                distances[neighbor] = distances[node] + 1
                queue.append(neighbor)
    
    return distances


def dfs_recursive(graph: Dict[int, List[Tuple[int, int]]], node: int, visited: Set[int]) -> None:
    """
    Recursive depth-first search.
    
    Args:
        graph: Adjacency list
        node: Current node
        visited: Set of visited nodes (modified in-place)
    """
    visited.add(node)
    for neighbor, _ in graph.get(node, []):
        if neighbor not in visited:
            dfs_recursive(graph, neighbor, visited)


def dijkstra(graph: Dict[int, List[Tuple[int, int]]], start: int) -> Dict[int, int]:
    """
    Dijkstra's shortest path algorithm.
    
    Returns:
        Dictionary mapping node to shortest distance from start
    """
    distances = {node: float('inf') for node in graph}
    distances[start] = 0
    pq = [(0, start)]
    
    while pq:
        curr_dist, node = heapq.heappop(pq)
        
        if curr_dist > distances[node]:
            continue
            
        for neighbor, weight in graph.get(node, []):
            new_dist = curr_dist + weight
            if new_dist < distances.get(neighbor, float('inf')):
                distances[neighbor] = new_dist
                heapq.heappush(pq, (new_dist, neighbor))
    
    return distances


def has_cycle_undirected(graph: Dict[int, List[Tuple[int, int]]]) -> bool:
    """Check if an undirected graph has a cycle."""
    visited = set()
    
    def dfs(node: int, parent: int) -> bool:
        visited.add(node)
        for neighbor, _ in graph.get(node, []):
            if neighbor not in visited:
                if dfs(neighbor, node):
                    return True
            elif neighbor != parent:
                return True
        return False
    
    for node in graph:
        if node not in visited:
            if dfs(node, -1):
                return True
    return False


def topological_sort(graph: Dict[int, List[Tuple[int, int]]], n: int) -> Optional[List[int]]:
    """
    Topological sort using Kahn's algorithm.
    
    Args:
        graph: Directed graph as adjacency list
        n: Number of nodes
        
    Returns:
        Topological ordering or None if cycle exists
    """
    in_degree = [0] * (n + 1)
    for node in graph:
        for neighbor, _ in graph[node]:
            in_degree[neighbor] += 1
    
    queue = deque([i for i in range(1, n + 1) if in_degree[i] == 0])
    result = []
    
    while queue:
        node = queue.popleft()
        result.append(node)
        
        for neighbor, _ in graph.get(node, []):
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
    
    return result if len(result) == n else None


# ============================================================
# Array/String Helpers
# ============================================================

def binary_search(arr: List[int], target: int) -> int:
    """
    Binary search for target in sorted array.
    
    Returns:
        Index of target or -1 if not found
    """
    left, right = 0, len(arr) - 1
    
    while left <= right:
        mid = (left + right) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    
    return -1


def lower_bound(arr: List[int], target: int) -> int:
    """Find the leftmost position where target can be inserted to keep array sorted."""
    return bisect.bisect_left(arr, target)


def upper_bound(arr: List[int], target: int) -> int:
    """Find the rightmost position where target can be inserted to keep array sorted."""
    return bisect.bisect_right(arr, target)


def longest_increasing_subsequence(arr: List[int]) -> int:
    """
    Find length of longest increasing subsequence.
    O(n log n) algorithm.
    """
    if not arr:
        return 0
    
    tails = []
    for num in arr:
        pos = bisect.bisect_left(tails, num)
        if pos == len(tails):
            tails.append(num)
        else:
            tails[pos] = num
    
    return len(tails)


# ============================================================
# Geometry Helpers
# ============================================================

def distance_2d(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """Calculate Euclidean distance between two 2D points."""
    return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)


def manhattan_distance(p1: Tuple[int, int], p2: Tuple[int, int]) -> int:
    """Calculate Manhattan distance between two points."""
    return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])


# ============================================================
# Data Structure Helpers
# ============================================================

class UnionFind:
    """Union-Find (Disjoint Set Union) data structure."""
    
    def __init__(self, n: int):
        """Initialize with n elements (0 to n-1)."""
        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n
    
    def find(self, x: int) -> int:
        """Find the root of x with path compression."""
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]
    
    def union(self, x: int, y: int) -> bool:
        """
        Union two elements.
        Returns True if they were in different components.
        """
        root_x, root_y = self.find(x), self.find(y)
        if root_x == root_y:
            return False
        
        if self.rank[root_x] < self.rank[root_y]:
            self.parent[root_x] = root_y
        elif self.rank[root_x] > self.rank[root_y]:
            self.parent[root_y] = root_x
        else:
            self.parent[root_y] = root_x
            self.rank[root_x] += 1
        
        self.components -= 1
        return True
    
    def connected(self, x: int, y: int) -> bool:
        """Check if two elements are in the same component."""
        return self.find(x) == self.find(y)


# ============================================================
# General Utilities
# ============================================================

def coordinate_compression(values: List[int]) -> Tuple[List[int], Dict[int, int]]:
    """
    Compress coordinates to smaller range [0, n-1].
    
    Returns:
        Tuple of (compressed values, mapping from original to compressed)
    """
    sorted_unique = sorted(set(values))
    mapping = {v: i for i, v in enumerate(sorted_unique)}
    compressed = [mapping[v] for v in values]
    return compressed, mapping

