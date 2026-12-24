import logging
import time
from collections.abc import Callable

from playwright.sync_api import Error as PlaywrightError

logger = logging.getLogger(__name__)


def with_retries[T](
    action: Callable[[], T],
    *,
    attempts: int = 3,
    base_delay: float = 2.0,
    retry_on: tuple[type[Exception], ...] = (PlaywrightError,),
    description: str = "",
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Call action, retrying on retry_on errors with a doubling delay between attempts."""
    for attempt in range(1, attempts + 1):
        try:
            return action()
        except retry_on as error:
            if attempt == attempts:
                raise
            delay = base_delay * 2 ** (attempt - 1)
            logger.warning(
                "%s failed (attempt %d/%d): %s; retrying in %.0fs",
                description,
                attempt,
                attempts,
                error,
                delay,
            )
            sleep(delay)
    raise ValueError("attempts must be at least 1")
