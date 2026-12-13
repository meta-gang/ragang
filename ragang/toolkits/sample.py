"""Recover the inputs actually seen by the final module, including older saved packets."""

from copy import deepcopy


def terminal_inputs(output, inputs=None):
    """Collect the evaluation inputs of the final module.

    Args:
        output: Output of the final module, which takes precedence.
        inputs: Parameters the final module received.

    Returns:
        The reference, conversation and normalized documents that were found.
    """
    inputs = inputs or {}
    fields = {}
    for key in ("reference", "reference_ids", "conversation", "standalone_query"):
        if key in output or key in inputs:
            fields[key] = deepcopy(output[key] if key in output else inputs[key])
    # Text and source IDs must come from the same packet. Never borrow another branch's IDs.
    for packet in (output, inputs):
        if "documents" not in packet and "ret_docs" not in packet:
            continue
        docs = packet.get("documents", packet.get("ret_docs"))
        if not isinstance(docs, list):
            break
        sources = packet.get("sources")
        normalized = []
        for i, doc in enumerate(docs):
            source = sources[i] if isinstance(sources, list) and len(sources) == len(docs) else None
            if isinstance(doc, dict):
                entry = {k: doc[k] for k in ("text", "source_id", "version")
                         if isinstance(doc.get(k), str) and doc[k].strip()}
            elif isinstance(doc, str):
                entry = {"text": doc}
                if isinstance(source, dict):
                    entry.update({k: source[k] for k in ("source_id", "version")
                                  if isinstance(source.get(k), str) and source[k].strip()})
            else:
                break
            if not isinstance(entry.get("text"), str) or not entry["text"].strip():
                break
            normalized.append(entry)
        else:
            fields["documents"] = normalized
        break
    return fields


def saved_inputs(state):
    """Collect the same inputs from a serialized state."""
    snapshots = state.get("snapshots") or {}
    packets = [p for group in snapshots.values() if isinstance(group, list) for p in group if isinstance(p, dict)]
    marked = [p for p in packets if p.get("is_answer") is True]
    if not marked:
        # Older snapshots may omit the terminal flag. Only a unique matching leaf is attributable.
        marked = [p for p in packets if "is_answer" not in p and not p.get("formed_output") and
                  isinstance(p.get("data"), dict) and state.get("gen") and p["data"].get("gen") == state["gen"]]
    fields = terminal_inputs(marked[0].get("data") or {}) if len(marked) == 1 else {}
    fields.update(state.get("evaluation_inputs") or {})
    return fields
