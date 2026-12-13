from ragang.core.network.socket_handler import SocketHandler
from ragang.core.network.request_context import current_request


class SocketSender:
    """Send engine progress to the dashboard."""
    def __init__(self, handler: SocketHandler):
        self.handler = handler

    async def send_module_status(self, mid: str, is_start: bool, *, query_id=None,
                                 execution_id=None, run_id=None, status=None):
        """Report that a module started or ended.

        Args:
            mid: Module ID.
            is_start: Whether the module started. Used only without ``status``.
            query_id: Query being processed.
            execution_id: Execution of the module.
            run_id: Run that the query belongs to.
            status: ``running``, ``completed`` or ``failed``.
        """
        await self.handler.broadcast('module-statu', {
            'module': mid,
            'statu': status or ('start' if is_start else 'end'),
            'query_id': query_id,
            'execution_id': execution_id,
            'run_id': run_id,
        })

    async def send_rag_preparation_sig(self, n_query: int):
        """Announce the number of queries, once per dashboard request."""
        context = current_request.get()
        if context is not None and context.preparation_sent:
            return
        await self.handler.broadcast('rag-on', {
            'query-num': n_query,
        })

    async def send_query_end(self, qid: str, *, run_id=None, status='completed'):
        """Report that a query ended, with its final status."""
        await self.handler.broadcast('ended-query', {
            'end-query': qid,
            'run_id': run_id,
            'status': status,
        })
