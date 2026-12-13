"""Topic subscriptions on top of the dashboard WebSocket."""

import json
import time
from collections import defaultdict
from typing import Dict, Set, Any, Callable, Awaitable, Optional
from websockets import ServerConnection
from ragang.core.network.request_context import correlated_payload


def _ts() -> float:
    return time.time()


class SocketHandler:
    """Keep topic subscriptions and deliver messages to subscribers.

    Subscribe and unsubscribe messages are handled here. Every other message goes to
    ``on_message``, which the server connects to ``Runner.dispatch``.

    Attributes:
        subscribers: Connections per topic.
        on_message: Coroutine function called with the message and its connection.
    """
    def __init__(self):
        self.subscribers: Dict[str, Set[ServerConnection]] = defaultdict(set)
        self.on_message: Optional[Callable[[dict, ServerConnection], Awaitable[None]]] = None

    def _normalize_topics(self, topics: Any) -> Set[str]:
        if isinstance(topics, str):
            return {topics}
        if isinstance(topics, (list, tuple, set)):
            return {t for t in topics if isinstance(t, str)}
        return set()

    async def subscribe(self, ws: ServerConnection, topics: Any):
        """Add a connection to topics.

        Args:
            ws: Connection to add.
            topics: One topic or a collection of topics.
        """
        for t in self._normalize_topics(topics):
            self.subscribers[t].add(ws)

    async def unsubscribe(self, ws: ServerConnection, topics: Any):
        """Remove a connection from topics.

        Args:
            ws: Connection to remove.
            topics: One topic or a collection of topics.
        """
        for t in self._normalize_topics(topics):
            self.subscribers[t].discard(ws)

    def _purge_ws(self, ws: ServerConnection):
        """Remove a closed connection from every topic."""
        for t in list(self.subscribers.keys()):
            self.subscribers[t].discard(ws)

    async def send(self, ws: ServerConnection, topic: str, payload: dict):
        """A status query replies only to its requester, without a subscription."""
        try:
            await ws.send(json.dumps({"topic": topic, "ts": _ts(), **correlated_payload(topic, payload)}, ensure_ascii=False))
        except Exception:
            # Disconnecting a client must not cancel its accepted evaluation.
            self._purge_ws(ws)

    async def broadcast(self, topic: str, payload: dict):
        """Send a message to every subscriber and drop the connections that failed.

        Args:
            topic: Topic of the message.
            payload: Message fields.
        """
        msg = {"topic": topic, "ts": _ts(), **correlated_payload(topic, payload)}
        dead = []
        for ws in list(self.subscribers.get(topic, set())):
            try:
                await ws.send(json.dumps(msg, ensure_ascii=False))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.subscribers[topic].discard(ws)

    async def handle_connection(self, ws: ServerConnection):
        """Serve one connection until it closes. Malformed messages are ignored.

        Args:
            ws: Accepted connection.
        """
        try:
            async for raw in ws:
                try:
                    msg = json.loads(raw)
                except Exception:
                    continue

                if not isinstance(msg, dict):
                    continue

                t = msg.get("topic")
                if not t or not isinstance(t, str):
                    continue

                if t == "subscribe":
                    await self.subscribe(ws, msg.get("topics") or [])
                    continue

                if t == "unsubscribe":
                    await self.unsubscribe(ws, msg.get("topics") or [])
                    continue

                if callable(self.on_message):
                    await self.on_message(msg, ws)

        finally:
            self._purge_ws(ws)
