from asyncio import Lock


def use_async_lock(lock: Lock):
    """Run the decorated coroutine function while holding a lock.

    Args:
        lock: Lock to acquire around each call.

    Returns:
        The decorator.
    """
    def decorator(method):
        async def wrapper(*args, **kwargs):
            async with lock:  # event-driven wait until lock acquired
                return await method(*args, **kwargs)
        return wrapper
    return decorator
