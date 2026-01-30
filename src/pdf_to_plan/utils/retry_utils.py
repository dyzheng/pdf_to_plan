"""Retry utilities with exponential backoff."""

import asyncio
import logging
from functools import wraps
from typing import Any, Callable, Optional, Type, TypeVar, Union

import backoff

logger = logging.getLogger(__name__)

T = TypeVar("T")


def retry_on_exception(
    max_tries: int = 5,
    exception: Union[Type[Exception], tuple[Type[Exception], ...]] = Exception,
    backoff_factor: float = 2.0,
    max_time: Optional[float] = None,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator to retry a function with exponential backoff.

    Args:
        max_tries: Maximum number of retry attempts
        exception: Exception type(s) to catch and retry
        backoff_factor: Multiplier for exponential backoff
        max_time: Maximum total time to spend retrying (seconds)

    Returns:
        Decorated function
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @backoff.on_exception(
            backoff.expo,
            exception,
            max_tries=max_tries,
            factor=backoff_factor,
            max_time=max_time,
            on_backoff=lambda details: logger.warning(
                f"Retrying {func.__name__} after {details['wait']:.2f}s "
                f"(attempt {details['tries']}/{max_tries})"
            ),
        )
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            return func(*args, **kwargs)

        return wrapper

    return decorator


def async_retry_on_exception(
    max_tries: int = 5,
    exception: Union[Type[Exception], tuple[Type[Exception], ...]] = Exception,
    backoff_factor: float = 2.0,
    max_time: Optional[float] = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator to retry an async function with exponential backoff.

    Args:
        max_tries: Maximum number of retry attempts
        exception: Exception type(s) to catch and retry
        backoff_factor: Multiplier for exponential backoff
        max_time: Maximum total time to spend retrying (seconds)

    Returns:
        Decorated async function
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @backoff.on_exception(
            backoff.expo,
            exception,
            max_tries=max_tries,
            factor=backoff_factor,
            max_time=max_time,
            on_backoff=lambda details: logger.warning(
                f"Retrying {func.__name__} after {details['wait']:.2f}s "
                f"(attempt {details['tries']}/{max_tries})"
            ),
        )
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            return await func(*args, **kwargs)

        return wrapper

    return decorator
