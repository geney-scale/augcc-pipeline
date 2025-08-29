"""
General-purpose helper library for competitive programming.

Generated from Gemini 2.5 Pro
Contains 11 helper functions covering:
- I/O parsing
- Math utilities
- Graph algorithms
- Array/string operations
- General utilities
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

def read_ints() -> List[int]:
    """Reads a line of space-separated integers from standard input."""
    return list(map(int, sys.stdin.readline().strip().split()))


def read_str() -> str:
    """Reads a single line from standard input as a string."""
    return sys.stdin.readline().strip()


def read_grid(n: int) -> List[List[int]]:
    """Reads a grid of size n x m from standard input."""
    grid = []
    for _ in range(n):
        row = list(map(int, sys.stdin.readline().strip().split()))
        grid.append(row)
    return grid


# ============================================================
# Math Utilities
# ============================================================

def gcd(a: int, b: int) -> int:
    """Calculates the greatest common divisor of two integers."""
    while b:
        a, b = b, a % b
    return a


def lcm(a: int, b: int) -> int:
    """Calculates the least common multiple of two integers."""
    if a == 0 or b == 0:
        return 0
    return abs(a * b) // gcd(a, b)


def power(base: int, exp: int, mod: int) -> int:
    """Calculates (base^exp) % mod using binary exponentiation."""
    res = 1
    base %= mod
    while exp > 0:
        if exp % 2 == 1:
            res = (res * base) % mod
        base = (base * base) % mod
        exp //= 2
    return res


def mod_inverse(n: int, mod: int) -> int:
    """Calculates the modular multiplicative inverse of n modulo mod."""
    return power(n, mod - 2, mod)


def prime_factorize(n: int) -> Dict[int, int]:
    """Finds the prime factorization of a given integer n."""
    factors = Counter()
    d = 2
    while d * d <= n:
        while n % d == 0:
            factors[d] += 1
            n //= d
        d += 1
    if n > 1:
        factors[n] += 1
    return dict(factors)


# ============================================================
# General Utilities
# ============================================================

def sieve(n: int) -> List[bool]:
    """Generates primes up to n using the Sieve of Eratosthenes."""
    is_prime = [True] * (n + 1)
    if n >= 0:
        is_prime[0] = False
    if n >= 1:
        is_prime[1] = False
    for p in range(2, int(n**0.5) + 1):
        if is_prime[p]:
            for multiple in range(p * p, n + 1, p):
                is_prime[multiple] = False
    return is_prime


class Combinatorics:
    """Class for efficient nCr and nPr calculations with modular arithmetic."""
    
    def __init__(self, n_max: int, mod: int):
        """
        Initialize with precomputed factorials.
        
        Args:
            n_max: Maximum value of n for nCr/nPr calculations
            mod: Modulus for calculations
        """
        self.mod = mod
        self.fact = [1] * (n_max + 1)
        self.inv_fact = [1] * (n_max + 1)
        
        # Compute factorials
        for i in range(1, n_max + 1):
            self.fact[i] = (self.fact[i-1] * i) % mod
        
        # Compute inverse factorials
        self.inv_fact[n_max] = pow(self.fact[n_max], mod - 2, mod)
        for i in range(n_max - 1, -1, -1):
            self.inv_fact[i] = (self.inv_fact[i + 1] * (i + 1)) % mod
    
    def nCr(self, n: int, r: int) -> int:
        """Calculate nCr (n choose r) modulo mod."""
        if r < 0 or r > n:
            return 0
        return (self.fact[n] * self.inv_fact[r] % self.mod) * self.inv_fact[n - r] % self.mod


# ============================================================
# Graph Helpers
# ============================================================

def bfs(graph: List[List[int]], start_node: int) -> List[int]:
    """
    Performs a Breadth-First Search on a graph.
    
    Args:
        graph: Adjacency list representation of the graph
        start_node: Starting node for BFS
        
    Returns:
        List of distances from start_node to all other nodes (-1 if unreachable)
    """
    n = len(graph)
    distances = [-1] * n
    distances[start_node] = 0
    queue = deque([start_node])
    
    while queue:
        u = queue.popleft()
        for v in graph[u]:
            if distances[v] == -1:
                distances[v] = distances[u] + 1
                queue.append(v)
    return distances






