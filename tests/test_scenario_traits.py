"""Regression tests for the personality traits used to generate questions."""

import ast
import inspect
import io
import textwrap
import tokenize
import unittest

from ragang.core.utils.query_generator.scenario_generator import ScenarioGenerator


class ScenarioTraitTests(unittest.TestCase):
    def test_previously_joined_traits_are_separate(self):
        traits = ScenarioGenerator.PERSONALITY_TRAITS
        self.assertIn("비이성적인", traits)
        self.assertIn("기만적인", traits)
        self.assertNotIn("비이성적인기만적인", traits)

    def test_list_entries_are_single_string_literals(self):
        """A missing comma silently joins two neighbouring strings into one entry."""
        source = textwrap.dedent(inspect.getsource(ScenarioGenerator))
        checked = 0
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.List):
                continue
            for entry in node.elts:
                if not (isinstance(entry, ast.Constant) and isinstance(entry.value, str)):
                    continue
                literal = ast.get_source_segment(source, entry)
                tokens = tokenize.generate_tokens(io.StringIO(f"({literal})").readline)
                strings = [token.string for token in tokens if token.type == tokenize.STRING]
                self.assertEqual(len(strings), 1, f"Missing comma between {strings}")
                checked += 1
        self.assertGreaterEqual(checked, len(ScenarioGenerator.PERSONALITY_TRAITS))


if __name__ == "__main__":
    unittest.main()
