"""Ask an OpenAI-compatible server for JSON, in a form that the server accepts.

Local servers differ in how they constrain an answer. ``json_schema`` is OpenAI's form, supported by
llama.cpp, Ollama, LM Studio and vLLM. llama-cpp-python accepts only ``json_object`` with a ``schema``
next to it. Plain ``json_object`` is the weakest form: the schema is written in the prompt. Every
answer is checked against the schema here, whichever form was used.
"""

import json

# From the strongest constraint to the weakest.
MODES = ("json_schema", "json_object_schema", "json_object_prompt")


def request_options(mode, prompt, schema):
    """Return the system prompt and the request fields of one form.

    Args:
        mode: One of ``MODES``.
        prompt: System prompt of the metric.
        schema: JSON schema of the answer.

    Returns:
        The prompt to send and the additional request fields.
    """
    if mode == "json_schema":
        return prompt, {"response_format": {
            "type": mode, "json_schema": {"name": "ragang_result", "strict": True, "schema": schema}}}
    if mode == "json_object_schema":
        return prompt, {"response_format": {"type": "json_object", "schema": schema}}
    instruction = "Return only one JSON value that satisfies this JSON schema, without any other text:\n"
    return f"{prompt}\n\n{instruction}{json.dumps(schema, ensure_ascii=False)}", {"response_format": {"type": "json_object"}}


_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def _is_type(value, name):
    if name in ("integer", "number"):
        return isinstance(value, int if name == "integer" else (int, float)) and not isinstance(value, bool)
    return name not in _TYPES or isinstance(value, _TYPES[name])


def matches_schema(value, schema, root=None):
    """Check a JSON value against the schema keywords that RAGANG and its evaluators use.

    Unknown keywords are ignored. Each metric still validates the meaning of its answer.

    Args:
        value: Parsed answer.
        schema: JSON schema.
        root: Schema that holds the ``$defs``. Defaults to ``schema``.

    Returns:
        Whether the value satisfies the schema.
    """
    root = schema if root is None else root
    if not isinstance(schema, dict):
        return schema is not False
    if "$ref" in schema:
        target = root
        for part in schema["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        return matches_schema(value, target, root)
    if "anyOf" in schema and not any(matches_schema(value, option, root) for option in schema["anyOf"]):
        return False
    if "enum" in schema and not any(type(value) is type(item) and value == item for item in schema["enum"]):
        return False
    names = schema.get("type", [])
    names = [names] if isinstance(names, str) else names
    if names and not any(_is_type(value, name) for name in names):
        return False
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        return (all(name in value for name in schema.get("required", ()))
                and all(matches_schema(item, properties.get(name, extra), root) for name, item in value.items()))
    if isinstance(value, list):
        return (schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", len(value))
                and all(matches_schema(item, schema.get("items", {}), root) for item in value))
    return True
