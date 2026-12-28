"""Serialize the existing browser worker across projection and observation."""
from threading import Lock

browser_execution_lock = Lock()
