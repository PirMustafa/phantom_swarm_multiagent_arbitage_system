"""Health monitoring with circuit breaker pattern."""
import time
from typing import Dict, Optional
from enum import Enum

from utils.logger import get_logger

logger = get_logger(__name__)


class CircuitState(Enum):
    CLOSED = "closed"        # Normal operation
    OPEN = "open"            # Failing, rejecting calls
    HALF_OPEN = "half_open"  # Testing if service recovered


class ScrapingBlockedError(Exception):
    """Raised when scraping is detected and blocked."""
    pass


class NoResultsError(Exception):
    """Raised when a scraper returns no results."""
    pass


class CircuitBreaker:
    """Circuit breaker for individual services."""
    
    def __init__(self, failure_threshold: int = 5, cooldown_seconds: int = 300):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None
        self.state = CircuitState.CLOSED
    
    def can_proceed(self) -> bool:
        """Check if the circuit allows requests."""
        if self.state == CircuitState.CLOSED:
            return True
        
        if self.state == CircuitState.OPEN:
            if self.last_failure_time and (time.time() - self.last_failure_time) > self.cooldown_seconds:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        
        # HALF_OPEN — allow one attempt
        return True
    
    def record_success(self):
        """Record a successful call."""
        self.failure_count = 0
        self.state = CircuitState.CLOSED
    
    def record_failure(self, error: Exception = None):
        """Record a failed call."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
            logger.warning(f"Circuit OPEN after {self.failure_count} failures")


class HealthMonitor:
    """Central health monitoring for all services."""
    
    def __init__(self, failure_threshold: int = 5, cooldown_seconds: int = 300):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._circuits: Dict[str, CircuitBreaker] = {}
        self._stats: Dict[str, dict] = {}
    
    def _get_circuit(self, service: str) -> CircuitBreaker:
        """Get or create a circuit breaker for a service."""
        if service not in self._circuits:
            self._circuits[service] = CircuitBreaker(
                failure_threshold=self.failure_threshold,
                cooldown_seconds=self.cooldown_seconds
            )
            self._stats[service] = {"successes": 0, "failures": 0, "total": 0}
        return self._circuits[service]
    
    def can_proceed(self, service: str) -> bool:
        """Check if a service is healthy enough to call."""
        circuit = self._get_circuit(service)
        can = circuit.can_proceed()
        if not can:
            logger.warning(f"Service '{service}' circuit is OPEN — skipping")
        return can
    
    def record_success(self, service: str):
        """Record successful service call."""
        circuit = self._get_circuit(service)
        circuit.record_success()
        self._stats[service]["successes"] += 1
        self._stats[service]["total"] += 1
    
    def record_failure(self, service: str, error: Exception = None):
        """Record failed service call."""
        circuit = self._get_circuit(service)
        circuit.record_failure(error)
        self._stats[service]["failures"] += 1
        self._stats[service]["total"] += 1
        logger.warning(f"Service '{service}' failure recorded: {error}")
    
    def get_status(self) -> Dict[str, dict]:
        """Get health status of all services."""
        status = {}
        for service, circuit in self._circuits.items():
            stats = self._stats.get(service, {})
            status[service] = {
                "state": circuit.state.value,
                "failure_count": circuit.failure_count,
                "successes": stats.get("successes", 0),
                "failures": stats.get("failures", 0),
                "total_calls": stats.get("total", 0),
            }
        return status
    
    def reset(self, service: str = None):
        """Reset circuit breaker(s)."""
        if service:
            if service in self._circuits:
                self._circuits[service] = CircuitBreaker(
                    failure_threshold=self.failure_threshold,
                    cooldown_seconds=self.cooldown_seconds
                )
                self._stats[service] = {"successes": 0, "failures": 0, "total": 0}
        else:
            self._circuits.clear()
            self._stats.clear()
