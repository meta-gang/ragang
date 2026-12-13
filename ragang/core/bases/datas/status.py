from ragang.core.bases.datas.linker import Dependency


class Status:
    """Links that are currently active while a flow runs.

    Attributes:
        flow_graph: All links of the flow.
        x_status: Links chosen by completed executions.
    """
    def __init__(self, flow_graph: list[tuple[str, str]]):
        self.flow_graph: list[tuple[str, str]] = flow_graph
        self.x_status: list[tuple[str, str]] = list()  # execution status (for dependency checking)

    def optimize_n_add_xs(self, cur_x: list[tuple[str, str]], source_mid: str | None = None):  # should optimize first and add current x statuses
        """Activate the links of an execution and drop the outdated ones.

        In a loop, everything downstream of a re-executed module is invalidated first.

        Args:
            cur_x: Links chosen by the execution.
            source_mid: Executed module, needed when it chose no link.
        """
        # find target tuples to remove in flow graph
        target_links: list[tuple[str, str]] = []

        for _, n_mid in cur_x:
            pending = [n_mid]
            visited: set[str] = set()
            while pending:
                current = pending.pop()
                if current in visited:
                    continue
                visited.add(current)
                for link in self.x_status:
                    if link[0] != current:
                        continue
                    target_links.append(link)
                    if link[1] not in visited:
                        pending.append(link[1])

        # Replace this execution's old outgoing choices as well as invalidated
        # descendants. Only actually selected edges can satisfy dependencies.
        sources = {src for src, _ in cur_x}
        if source_mid is not None:
            sources.add(source_mid)
        self.x_status = [
            link for link in self.x_status
            if link not in target_links and link[0] not in sources
        ]
        self.x_status.extend(link for link in dict.fromkeys(cur_x) if link not in self.x_status)

    def check_dependencies(self, dep: Dependency) -> bool:  # TODO: do we also need to acquire lock here?
        """Check whether a module can run.

        Args:
            dep: Dependency of the module.

        Returns:
            Whether any (OR) or every (AND) link is active.
        """
        check = any if dep.is_or else all
        return check(dependency in self.x_status for dependency in dep.dependencies)

    def active(self, source: str, destination: str) -> bool:
        """Return whether a link is active."""
        return (source, destination) in self.x_status

    def find_loop_before_mid(self, target_mid: str, dept_mids: list[str]) -> str:
        """Search downstream of a module for one of the given modules.

        Args:
            target_mid: Module to start from.
            dept_mids: Modules to look for.

        Returns:
            The first module found, or ``None``.
        """
        department_ids = set(dept_mids)
        pending = [target_mid]
        visited: set[str] = set()

        while pending:
            current = pending.pop()
            if current in visited:
                continue
            visited.add(current)
            if current in department_ids:
                return current

            pending.extend(
                destination
                for source, destination in self.flow_graph
                if source == current and destination not in visited
            )
        return None
