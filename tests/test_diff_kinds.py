"""``classify_diff``: which kinds of difference a notebook has from the base (Story 41.7).

Each test writes a notebook of the contract's seven cells, changes one place,
and asks what kinds the change has. Nothing is run.
"""

from __future__ import annotations

import pytest

from insight_blueprint.models.run import DiffKind
from skills._shared.diff_kinds import classify_diff, fixable_by

F1, F2, F3, OUT = DiffKind.F1, DiffKind.F2, DiffKind.F3, DiffKind.outside

IMPORTS = "import numpy as np\nimport pandas as pd\nimport random\n"
LOAD = "raw_df = pd.read_csv('a.csv')\n"
PREP = "df = raw_df.copy()\n"
ANALYSIS = "res = df['x'].mean()\n"
VIZ = "fig = None\n"
VERDICT = "verdict = {}\n"
LINEAGE = "session = None\n"
CELLS = ("imports", "data_load", "data_prep", "analysis", "viz", "verdict", "lineage")


def notebook(**bodies: str) -> str:
    """A notebook of the seven cells; *bodies* replaces the body of a cell by name."""
    default = dict(
        zip(CELLS, (IMPORTS, LOAD, PREP, ANALYSIS, VIZ, VERDICT, LINEAGE), strict=True)
    )
    default.update(bodies)
    return "".join(f"# %% {name}\n{default[name]}" for name in CELLS)


def kinds(before: str, after: str) -> list[DiffKind]:
    return classify_diff(before, after)


def prep(body: str) -> dict[str, str]:
    return {"data_prep": body}


class TestWhatIsNotRead:
    def test_equal_texts_differ_in_no_kind(self) -> None:
        assert kinds("a", "a") == []

    def test_a_comment_only_change_differs_in_no_kind(self) -> None:
        after = notebook(data_prep=PREP + "# why this copy\n\n\n")
        assert kinds(notebook(), after) == []

    def test_a_blank_line_only_change_differs_in_no_kind(self) -> None:
        assert kinds(notebook(), notebook(analysis="\n" + ANALYSIS)) == []

    def test_a_notebook_that_does_not_parse_is_outside(self) -> None:
        assert kinds(notebook(), notebook(data_prep="df = (\n")) == [OUT]
        assert kinds(notebook(data_prep="df = (\n"), notebook()) == [OUT]

    def test_a_deeply_nested_notebook_is_outside(self) -> None:
        deep = "x = " + "(" * 5000 + "1" + ")" * 5000 + "\n"
        assert kinds(notebook(), notebook(analysis=deep)) == [OUT]

    def test_a_notebook_that_is_not_the_seven_cells_is_outside(self) -> None:
        assert kinds("print(1)\n", "print(2)\n") == [OUT]
        assert kinds(notebook(), notebook().replace("# %% viz\n", "")) == [OUT]

    def test_a_statement_moved_to_another_cell_is_outside_though_the_code_is_equal(
        self,
    ) -> None:
        before = notebook(data_prep="a = 1\nb = 2\n", analysis="c = 3\n")
        after = notebook(data_prep="a = 1\n", analysis="b = 2\nc = 3\n")
        assert kinds(before, after) == [OUT]

    def test_a_new_statement_is_outside(self) -> None:
        after = notebook(data_prep=PREP + "df = df.dropna()\n")
        assert kinds(notebook(), after) == [OUT]

    def test_a_change_in_the_data_load_cell_is_outside(self) -> None:
        after = notebook(data_load="raw_df = pd.read_csv('b.csv')\n")
        assert kinds(notebook(), after) == [OUT]

    def test_a_join_changed_in_the_data_load_cell_is_outside(self) -> None:
        before = notebook(data_load="raw_df = a.merge(b, on='k')\n")
        after = notebook(data_load="raw_df = a.merge(b, on='k', validate='m:1')\n")
        assert kinds(before, after) == [OUT]

    def test_a_notebook_is_never_run_to_be_read(self) -> None:
        after = notebook(analysis="raise SystemExit(3)\n")
        assert kinds(notebook(), after) == [OUT]


MERGE_PLAIN = "df = a.merge(b, on='k', how='left')\n"
MERGE_VALID = "df = a.merge(b, on='k', how='left', validate='{}')\n"
SESSION = "session = LineageSession(df)\n"
IMPORT_SESSION = IMPORTS + "from insight_blueprint.lineage import LineageSession\n"
COUNTED = "df = session.merge(a, b, on='k', how='left', expect='{}')\n"


class TestF1:
    @pytest.mark.parametrize("word", ["m:1", "1:1", "many_to_one", "one_to_one"])
    def test_a_validate_of_one_side_added_is_f1(self, word: str) -> None:
        after = notebook(**prep(MERGE_VALID.format(word)))
        assert kinds(notebook(**prep(MERGE_PLAIN)), after) == [F1]

    @pytest.mark.parametrize("old", ["m:m", "1:m"])
    def test_a_validate_of_many_sides_set_to_one_side_is_f1(self, old: str) -> None:
        before = notebook(**prep(MERGE_VALID.format(old)))
        after = notebook(**prep(MERGE_VALID.format("m:1")))
        assert kinds(before, after) == [F1]

    def test_a_validate_set_to_m_to_m_is_outside(self) -> None:
        before = notebook(**prep(MERGE_VALID.format("m:1")))
        after = notebook(**prep(MERGE_VALID.format("m:m")))
        assert kinds(before, after) == [OUT]

    def test_a_validate_removed_is_outside(self) -> None:
        before = notebook(**prep(MERGE_VALID.format("m:1")))
        assert kinds(before, notebook(**prep(MERGE_PLAIN))) == [OUT]

    def test_a_validate_that_is_not_a_constant_is_outside(self) -> None:
        before = notebook(**prep(MERGE_PLAIN))
        after = notebook(**prep("df = a.merge(b, on='k', how='left', validate=w)\n"))
        assert kinds(before, after) == [OUT]

    def test_one_computed_validate_replaced_by_another_is_outside(self) -> None:
        before = notebook(**prep("df = a.merge(b, on='k', validate=u)\n"))
        after = notebook(**prep("df = a.merge(b, on='k', validate=w)\n"))
        assert kinds(before, after) == [OUT]

    @pytest.mark.parametrize(
        "after_merge",
        [
            "df = a.merge(b, on='j', how='left', validate='m:1')\n",
            "df = a.merge(b, left_on='k', right_on='j', how='left', validate='m:1')\n",
            "df = a.merge(b, on='k', how='inner', validate='m:1')\n",
            "df = a.merge(c, on='k', how='left', validate='m:1')\n",
            "df = c.merge(b, on='k', how='left', validate='m:1')\n",
        ],
        ids=["key", "key-names", "how", "right-table", "left-table"],
    )
    def test_a_key_how_or_table_changed_is_outside(self, after_merge: str) -> None:
        before = notebook(**prep(MERGE_VALID.format("m:1")))
        assert kinds(before, notebook(**prep(after_merge))) == [OUT]

    def test_a_how_left_out_reads_as_inner(self) -> None:
        before = notebook(**prep("df = a.merge(b, on='k')\n"))
        after = notebook(
            **prep("df = a.merge(b, on='k', how='inner', validate='m:1')\n")
        )
        assert kinds(before, after) == [F1]

    def test_the_order_of_the_keywords_does_not_matter(self) -> None:
        before = notebook(**prep("df = a.merge(b, on='k', how='left')\n"))
        after = notebook(
            **prep("df = a.merge(b, validate='m:1', how='left', on='k')\n")
        )
        assert kinds(before, after) == [F1]

    def test_positional_arguments_read_as_their_names(self) -> None:
        before = notebook(**prep("df = a.merge(b, 'left', 'k')\n"))
        after = notebook(
            **prep("df = a.merge(b, how='left', on='k', validate='m:1')\n")
        )
        assert kinds(before, after) == [F1]

    def test_a_function_form_reads_like_the_method_form(self) -> None:
        before = notebook(**prep("df = pd.merge(a, b, on='k', how='left')\n"))
        after = notebook(**prep(MERGE_VALID.format("m:1")))
        assert kinds(before, after) == [F1]

    def test_a_pandas_merge_becomes_the_counted_merge_with_the_same_key_and_how(
        self,
    ) -> None:
        before = notebook(imports=IMPORT_SESSION, data_prep=SESSION + MERGE_PLAIN)
        after = notebook(
            imports=IMPORT_SESSION, data_prep=SESSION + COUNTED.format("m:1")
        )
        assert kinds(before, after) == [F1]

    def test_a_counted_merge_set_from_m_to_m_to_one_side_is_f1(self) -> None:
        before = notebook(
            imports=IMPORT_SESSION, data_prep=SESSION + COUNTED.format("m:m")
        )
        after = notebook(
            imports=IMPORT_SESSION, data_prep=SESSION + COUNTED.format("m:1")
        )
        assert kinds(before, after) == [F1]

    def test_a_counted_expect_takes_no_pandas_word(self) -> None:
        before = notebook(
            imports=IMPORT_SESSION, data_prep=SESSION + COUNTED.format("m:m")
        )
        after = notebook(
            imports=IMPORT_SESSION, data_prep=SESSION + COUNTED.format("many_to_one")
        )
        assert kinds(before, after) == [OUT]

    def test_a_counted_merge_dropped_for_a_pandas_merge_is_outside(self) -> None:
        before = notebook(
            imports=IMPORT_SESSION, data_prep=SESSION + COUNTED.format("m:m")
        )
        after = notebook(
            imports=IMPORT_SESSION,
            data_prep=SESSION
            + MERGE_VALID.format("m:1").replace("a.merge(b", "a.merge(b"),
        )
        assert kinds(before, after) == [OUT]

    def test_a_counted_merge_called_on_another_session_is_outside(self) -> None:
        two = SESSION + "other_session = LineageSession(df)\n"
        before = notebook(imports=IMPORT_SESSION, data_prep=two + COUNTED.format("m:m"))
        after = notebook(
            imports=IMPORT_SESSION,
            data_prep=two + COUNTED.format("m:1").replace("session.", "other_session."),
        )
        assert kinds(before, after) == [OUT]

    def test_a_merge_with_a_starred_argument_changes_only_to_outside(self) -> None:
        before = notebook(**prep("df = a.merge(*args)\n"))
        after = notebook(**prep("df = a.merge(*args, validate='m:1')\n"))
        assert kinds(before, after) == [OUT]


SEED_BEFORE = "rng = np.random.default_rng()\n"


class TestF2:
    def test_a_seed_given_to_a_generator_is_f2(self) -> None:
        before = notebook(**prep(PREP + SEED_BEFORE))
        after = notebook(**prep(PREP + "rng = np.random.default_rng(42)\n"))
        assert kinds(before, after) == [F2]

    def test_a_seed_given_by_keyword_to_a_generator_is_f2(self) -> None:
        before = notebook(**prep(PREP + SEED_BEFORE))
        after = notebook(**prep(PREP + "rng = np.random.default_rng(seed=42)\n"))
        assert kinds(before, after) == [F2]

    def test_a_none_seed_given_a_number_is_f2(self) -> None:
        before = notebook(**prep(PREP + "rng = np.random.default_rng(None)\n"))
        after = notebook(**prep(PREP + "rng = np.random.default_rng(7)\n"))
        assert kinds(before, after) == [F2]

    def test_a_random_state_given_to_a_sample_is_f2(self) -> None:
        before = notebook(analysis="part = df.sample(frac=0.5)\n")
        after = notebook(analysis="part = df.sample(frac=0.5, random_state=0)\n")
        assert kinds(before, after) == [F2]

    def test_a_random_state_given_to_a_split_is_f2(self) -> None:
        split = "sklearn.model_selection.train_test_split"
        head = IMPORTS + "import sklearn.model_selection\n"
        before = notebook(imports=head, analysis=f"t = {split}(df, test_size=0.2)\n")
        after = notebook(
            imports=head, analysis=f"t = {split}(df, test_size=0.2, random_state=3)\n"
        )
        assert kinds(before, after) == [F2]

    def test_a_seed_given_to_a_stdlib_generator_is_f2(self) -> None:
        before = notebook(analysis="r = random.Random()\n")
        after = notebook(analysis="r = random.Random(5)\n")
        assert kinds(before, after) == [F2]

    def test_a_seed_statement_added_is_f2(self) -> None:
        before = notebook(analysis="x = np.random.normal()\n")
        after = notebook(analysis="np.random.seed(0)\nx = np.random.normal()\n")
        assert kinds(before, after) == [F2]

    def test_a_stdlib_seed_statement_added_is_f2(self) -> None:
        before = notebook(analysis="x = random.random()\n")
        after = notebook(analysis="random.seed(1)\nx = random.random()\n")
        assert kinds(before, after) == [F2]

    def test_a_seed_statement_added_beside_one_the_base_had_is_f2(self) -> None:
        before = notebook(analysis="np.random.seed(1)\nx = 1\n")
        after = notebook(analysis="np.random.seed(1)\nrandom.seed(2)\nx = 1\n")
        assert kinds(before, after) == [F2]

    def test_a_seed_value_that_was_there_and_changed_is_outside(self) -> None:
        before = notebook(**prep(PREP + "rng = np.random.default_rng(1)\n"))
        after = notebook(**prep(PREP + "rng = np.random.default_rng(2)\n"))
        assert kinds(before, after) == [OUT]

    def test_a_seed_statement_value_changed_is_outside(self) -> None:
        before = notebook(analysis="np.random.seed(1)\nx = 1\n")
        after = notebook(analysis="np.random.seed(2)\nx = 1\n")
        assert kinds(before, after) == [OUT]

    def test_a_seed_removed_is_outside(self) -> None:
        before = notebook(**prep(PREP + "rng = np.random.default_rng(1)\n"))
        assert kinds(before, notebook(**prep(PREP + SEED_BEFORE))) == [OUT]

    def test_a_seed_statement_removed_is_outside(self) -> None:
        before = notebook(analysis="np.random.seed(1)\nx = 1\n")
        assert kinds(before, notebook(analysis="x = 1\n")) == [OUT]

    @pytest.mark.parametrize("seed", ["True", "1.5", "'a'", "s", "1 + 1"])
    def test_a_seed_that_is_not_a_whole_number_is_outside(self, seed: str) -> None:
        before = notebook(**prep(PREP + SEED_BEFORE))
        after = notebook(**prep(PREP + f"rng = np.random.default_rng({seed})\n"))
        assert kinds(before, after) == [OUT]

    def test_a_seed_statement_that_is_not_a_whole_number_is_outside(self) -> None:
        before = notebook(analysis="x = np.random.normal()\n")
        after = notebook(analysis="np.random.seed(s)\nx = np.random.normal()\n")
        assert kinds(before, after) == [OUT]

    def test_a_seed_statement_added_in_the_data_load_cell_is_outside(self) -> None:
        after = notebook(data_load=LOAD + "np.random.seed(1)\n")
        assert kinds(notebook(), after) == [OUT]

    @pytest.mark.parametrize(
        ("draw", "seed"),
        [
            ("x = np.random.normal()\n", "np.random.seed(0)\n"),
            ("x = random.random()\n", "random.seed(0)\n"),
            ("def f():\n    return np.random.normal()\n", "np.random.seed(0)\n"),
        ],
    )
    def test_a_seed_statement_after_a_draw_of_its_family_is_outside(
        self, draw: str, seed: str
    ) -> None:
        # The draw ran before the seed: the break would go and the numbers still change.
        before = notebook(analysis=draw)
        assert kinds(before, notebook(analysis=draw + seed)) == [OUT]
        assert kinds(before, notebook(analysis=draw, lineage=LINEAGE + seed)) == [OUT]

    def test_a_seed_statement_after_a_draw_of_the_other_family_is_f2(self) -> None:
        before = notebook(analysis="x = random.random()\ny = np.random.normal()\n")
        after = notebook(
            analysis="x = random.random()\nnp.random.seed(0)\ny = np.random.normal()\n"
        )
        assert kinds(before, after) == [F2]

    def test_a_seed_statement_in_an_earlier_cell_than_the_draw_is_f2(self) -> None:
        before = notebook(analysis="x = np.random.normal()\n")
        after = notebook(
            imports=IMPORTS + "np.random.seed(0)\n", analysis="x = np.random.normal()\n"
        )
        assert kinds(before, after) == [F2]

    @pytest.mark.parametrize(
        "block",
        [
            "def f():\n    np.random.seed(1)\n",
            "for i in x:\n    np.random.seed(1)\n",
            "with a:\n    np.random.seed(1)\n",
            "try:\n    np.random.seed(1)\nexcept E:\n    pass\n",
        ],
    )
    def test_a_seed_statement_not_at_module_level_stays_in_the_skeleton(
        self, block: str
    ) -> None:
        before = notebook(analysis="x = 1\n" + block.replace("(1)", "(5)"))
        after = notebook(analysis="x = 1\n" + block)
        assert kinds(notebook(analysis="x = 1\n"), after) == [OUT]
        assert kinds(before, after) == [OUT]

    def test_a_second_seed_statement_of_a_family_the_base_seeds_is_outside(
        self,
    ) -> None:
        before = notebook(analysis="np.random.seed(1)\nx = 1\n")
        after = notebook(analysis="np.random.seed(1)\nnp.random.seed(2)\nx = 1\n")
        assert kinds(before, after) == [OUT]

    def test_a_seed_the_base_made_in_a_function_counts_as_seeding_the_family(
        self,
    ) -> None:
        before = notebook(analysis="def f():\n    np.random.seed(1)\n")
        after = notebook(
            analysis="def f():\n    np.random.seed(1)\nnp.random.seed(2)\n"
        )
        assert kinds(before, after) == [OUT]

    def test_two_seed_statements_of_one_new_family_added_at_once_are_outside(
        self,
    ) -> None:
        before = notebook(analysis="x = 1\n")
        after = notebook(analysis="np.random.seed(1)\nnp.random.seed(2)\nx = 1\n")
        assert kinds(before, after) == [OUT]

    def test_a_seed_statement_of_the_other_family_is_f2(self) -> None:
        before = notebook(analysis="np.random.seed(1)\nx = 1\n")
        after = notebook(analysis="np.random.seed(1)\nrandom.seed(2)\nx = 1\n")
        assert kinds(before, after) == [F2]

    def test_a_seed_statement_added_inside_a_new_block_is_outside(self) -> None:
        before = notebook(analysis="x = 1\n")
        after = notebook(analysis="if x:\n    np.random.seed(1)\nx = 1\n")
        assert kinds(before, after) == [OUT]


FIELDS = (
    "results = {{'lower': {lower}, 'upper': res.upper, 'level': {level},"
    " 'metrics': {{'m': {{'p_value': {p}}}}}}}\n"
)


def analysis(lower: str = "res.lower", level: str = "0.95", p: str = "res.p") -> str:
    return ANALYSIS + FIELDS.format(lower=lower, level=level, p=p)


SWAP = (
    "results = {'lower': lo, 'upper': hi}\n",
    "results = {'lower': hi, 'upper': hi}\n",
)
READS_RESULTS = "verdict = {'metrics': results.get('metrics', {})}\n"


class TestAFieldSomethingReadsIsNoF3:
    """A value put right in a field must not reach a computation (US-2 AC 2)."""

    @pytest.mark.parametrize(
        "reader",
        [
            "kept = df[df['x'] <= results['lower']]\n",
            "kept = df[df['x'] <= results.get('lower')]\n",
            "r = results\nkept = df[df['x'] <= r['lower']]\n",
            "kept = pick(results)\n",
            "print(results)\n",
            "kept = [v for v in results.values()]\n",
        ],
    )
    def test_the_results_read_in_the_analysis_cell_make_the_change_outside(
        self, reader: str
    ) -> None:
        before, after = (notebook(analysis=body + reader) for body in SWAP)
        assert kinds(before, after) == [OUT]

    def test_the_results_read_in_the_viz_cell_make_the_change_outside(self) -> None:
        before, after = (
            notebook(analysis=body, viz="ax.plot(results)\n") for body in SWAP
        )
        assert kinds(before, after) == [OUT]

    @pytest.mark.parametrize(
        "reader",
        [
            "n = results['metrics']['m']['interval']['lower']\n",
            "n = verdict['lower']\n",
            "n = something.get('lower')\n",
        ],
    )
    def test_the_key_written_anywhere_else_makes_the_change_outside(
        self, reader: str
    ) -> None:
        before, after = (
            notebook(analysis=body, verdict=READS_RESULTS + reader) for body in SWAP
        )
        assert kinds(before, after) == [OUT]

    def test_a_column_that_only_shares_the_name_of_the_field_is_outside_too(
        self,
    ) -> None:
        # The text of the key is all the command reads; the analyst is asked.
        prep = "df = raw_df[raw_df['level'] > 2]\n"
        before = notebook(data_prep=prep, analysis="results = {'level': 95}\n")
        after = notebook(data_prep=prep, analysis="results = {'level': 0.95}\n")
        assert kinds(before, after) == [OUT]

    def test_the_verdict_and_lineage_cells_may_read_the_results(self) -> None:
        close = "session.close(raw_df=raw_df, df_clean=df, results=results)\n"
        before, after = (
            notebook(analysis=body, verdict=READS_RESULTS, lineage=close)
            for body in SWAP
        )
        assert kinds(before, after) == [F3]

    def test_another_key_written_elsewhere_does_not_matter(self) -> None:
        before, after = (
            notebook(data_prep="df = raw_df[raw_df['upper'] > 2]\n", analysis=body)
            for body in SWAP
        )
        assert kinds(before, after) == [F3]

    def test_the_same_key_of_a_field_that_holds_a_computation_is_no_read(self) -> None:
        body = "results = {{'lower': {}, 'a': {{'lower': m - h, 'upper': m + h}}}}\n"
        before = notebook(analysis=body.format("lo"))
        after = notebook(analysis=body.format("hi"))
        assert kinds(before, after) == [F3]

    def test_a_dict_named_results_inside_a_function_is_not_read_as_fields(self) -> None:
        body = "def f(x, y):\n    results = {{'p_value': {0}}}\n    return results['p_value'] * 2\n"
        before = notebook(analysis=body.format("x"))
        after = notebook(analysis=body.format("y"))
        assert kinds(before, after) == [OUT]


class TestF3:
    def test_a_dict_passed_to_a_call_inside_the_results_is_outside(self) -> None:
        # What the call does with the dict is a computation of its own.
        before = notebook(analysis="res = 1\nresults = build({'lower': lo})\n")
        after = notebook(analysis="res = 1\nresults = build({'lower': hi})\n")
        assert kinds(before, after) == [OUT]

    def test_a_dict_nested_in_a_list_of_the_results_is_read(self) -> None:
        before = notebook(analysis="results = {'metrics': [{'lower': lo}]}\n")
        after = notebook(analysis="results = {'metrics': [{'lower': hi}]}\n")
        assert kinds(before, after) == [F3]

    def test_an_assignment_to_two_targets_is_outside(self) -> None:
        # The key of one target would stand for the value of the other.
        before = notebook(analysis="results = other = {'p_value': a}\n")
        after = notebook(analysis="results = other = {'p_value': b}\n")
        assert kinds(before, after) == [OUT]

    def test_a_field_given_another_name_is_f3(self) -> None:
        before = notebook(analysis=analysis(lower="res.lo"))
        after = notebook(analysis=analysis(lower="res.lower"))
        assert kinds(before, after) == [F3]

    def test_a_p_value_assigned_by_subscript_given_another_attribute_is_f3(
        self,
    ) -> None:
        before = notebook(analysis=analysis(p="res.pvalue"))
        after = notebook(analysis=analysis(p="float(res.p)"))
        assert kinds(before, after) == [F3]

    @pytest.mark.parametrize(
        "value",
        [
            "res",
            "res.a.b",
            "tbl['p']",
            "tbl[0]",
            "float(res.p)",
            "int(n)",
            "round(res.p, 3)",
        ],
    )
    def test_a_field_may_hold_a_name_an_attribute_a_constant_index_or_a_wrap(
        self, value: str
    ) -> None:
        before = notebook(analysis=analysis(p="other"))
        after = notebook(analysis=analysis(p=value))
        assert kinds(before, after) == [F3]

    @pytest.mark.parametrize(
        "value",
        ["res.p * 2", "0.5", "tbl[i]", "f(res.p)", "1 - res.p", "round(res.p, n)"],
    )
    def test_a_field_given_a_computation_or_a_number_is_outside(
        self, value: str
    ) -> None:
        before = notebook(analysis=analysis(p="other"))
        after = notebook(analysis=analysis(p=value))
        assert kinds(before, after) == [OUT]

    def test_a_level_set_inside_zero_to_one_is_f3(self) -> None:
        before = notebook(analysis=analysis(level="95"))
        after = notebook(analysis=analysis(level="0.95"))
        assert kinds(before, after) == [F3]

    @pytest.mark.parametrize("level", ["0", "1", "1.5", "-0.1", "True"])
    def test_a_level_set_outside_zero_to_one_is_outside(self, level: str) -> None:
        before = notebook(analysis=analysis(level="0.95"))
        after = notebook(analysis=analysis(level=level))
        assert kinds(before, after) == [OUT]

    @pytest.mark.parametrize(
        ("old", "new"),
        [("0.95", "0.99"), ("90", "0.95"), ("0.5", "0.95"), ("95", "0.9")],
    )
    def test_a_level_changes_only_by_a_hundredth(self, old: str, new: str) -> None:
        before = notebook(analysis=analysis(level=old))
        assert kinds(before, notebook(analysis=analysis(level=new))) == [OUT]

    def test_a_level_given_a_percent_as_a_fraction_is_f3(self) -> None:
        before = notebook(analysis=analysis(level="90"))
        assert kinds(before, notebook(analysis=analysis(level="0.9"))) == [F3]

    @pytest.mark.parametrize(("old", "new"), [("0.95", "0.0095"), ("1", "0.01")])
    def test_a_level_that_was_no_percent_is_not_divided_again(
        self, old: str, new: str
    ) -> None:
        before = notebook(analysis=analysis(level=old))
        assert kinds(before, notebook(analysis=analysis(level=new))) == [OUT]

    def test_a_level_given_a_name_is_outside(self) -> None:
        before = notebook(analysis=analysis(level="0.95"))
        after = notebook(analysis=analysis(level="lv"))
        assert kinds(before, after) == [OUT]

    @pytest.mark.parametrize(
        "key", ["judgment", "value", "hypothesis_direction", "sample_size"]
    )
    def test_a_judgment_a_value_or_a_size_field_changed_is_outside(
        self, key: str
    ) -> None:
        make = "verdict = {{'" + key + "': {}}}\n"
        before = notebook(verdict=make.format("a"))
        after = notebook(verdict=make.format("b"))
        assert kinds(before, after) == [OUT]

    def test_a_field_of_the_verdict_cell_is_read_too(self) -> None:
        make = "verdict = {{'p_value': {}}}\n"
        before = notebook(verdict=make.format("res.a"))
        after = notebook(verdict=make.format("res.b"))
        assert kinds(before, after) == [F3]

    def test_a_field_outside_the_analysis_and_verdict_cells_is_not_read(self) -> None:
        make = "results = {{'p_value': {}}}\n"
        before = notebook(data_prep=make.format("res.a"))
        after = notebook(data_prep=make.format("res.b"))
        assert kinds(before, after) == [OUT]


class TestADictWithAnotherNameHoldsNoField:
    """A dict made before ``results`` can be read by its own name (US-2 AC 2)."""

    @pytest.mark.parametrize(
        "body",
        [
            "d = {{}}\nresults = d\nresults['lower'] = {}\n"
            "results['value'] = list(d.values())[0]\n",
            "ci = {{}}\nresults = {{'ci': ci}}\nresults['ci']['lower'] = {}\n"
            "results['value'] = sum(ci.values())\n",
        ],
    )
    def test_a_field_put_into_a_dict_made_earlier_is_outside(self, body: str) -> None:
        before = notebook(analysis=body.format("lo"))
        assert kinds(before, notebook(analysis=body.format("hi2"))) == [OUT]

    def test_an_item_written_later_does_not_read_the_dict_written_out(self) -> None:
        later = "results['n'] = len(df)\n"
        before, after = (notebook(analysis=body + later) for body in SWAP)
        assert kinds(before, after) == [F3]


class TestFieldsOfTheContractObjectsOnly:
    @pytest.mark.parametrize(
        "make",
        [
            "helper = {{'p_value': {}}}\n",
            "show({{'p_value': {}}})\n",
            "other['p_value'] = {}\n",
            "other['a']['p_value'] = {}\n",
            # Written after the dict was made: the dict may have another name by then.
            "results['p_value'] = {}\n",
            "results['metrics'][0]['p_value'] = {}\n",
            "results['metrics'][0] = {{'p_value': {}}}\n",
        ],
    )
    def test_a_field_outside_results_and_verdict_is_outside(self, make: str) -> None:
        before = notebook(analysis=make.format("res.a"))
        assert kinds(before, notebook(analysis=make.format("res.b"))) == [OUT]

    @pytest.mark.parametrize(
        "make",
        [
            "results = {{'metrics': [{{'p_value': {}}}]}}\n",
            "verdict = {{'a': {{'p_value': {}}}}}\n",
        ],
    )
    def test_a_field_inside_them_is_f3(self, make: str) -> None:
        before = notebook(analysis=make.format("res.a"))
        assert kinds(before, notebook(analysis=make.format("res.b"))) == [F3]


class TestSeveralKindsAtOnce:
    def test_f1_and_f2_come_in_the_order_of_diffkind(self) -> None:
        before = notebook(data_prep=MERGE_PLAIN, analysis="x = np.random.normal()\n")
        after = notebook(
            data_prep=MERGE_VALID.format("m:1"),
            analysis="np.random.seed(0)\nx = np.random.normal()\n",
        )
        assert kinds(before, after) == [F1, F2]

    def test_all_three_kinds_at_once(self) -> None:
        before = notebook(data_prep=MERGE_PLAIN, analysis=analysis(lower="res.lo"))
        after = notebook(
            data_prep=MERGE_VALID.format("m:1"),
            analysis=analysis(lower="res.lower") + "np.random.seed(2)\n",
        )
        assert kinds(before, after) == [F1, F2, F3]

    def test_a_change_no_kind_holds_beside_a_legal_one_adds_outside(self) -> None:
        before = notebook(data_prep=MERGE_PLAIN, analysis="x = 1\n")
        after = notebook(data_prep=MERGE_VALID.format("m:1"), analysis="x = 2\n")
        assert kinds(before, after) == [F1, OUT]

    def test_an_illegal_change_of_a_kind_adds_outside_and_not_the_kind(self) -> None:
        before = notebook(data_prep=MERGE_VALID.format("m:1"))
        after = notebook(data_prep=MERGE_VALID.format("m:m"))
        assert kinds(before, after) == [OUT]


# --- which kind fixes a break ---------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "observed", "expected"),
    [
        ("join_cardinality", {"joins": 1, "unvalidated": 1}, DiffKind.F1),
        ("seeded_random", {"random_calls": 1, "unseeded": 1}, DiffKind.F2),
        ("p_value_range", {"p_values": 1, "p_out_of_range": 1}, DiffKind.F3),
        ("no_try", {"try_blocks": 1}, None),
        ("grain_unique", {"duplicated": 2}, None),
        ("finite_values", {"non_finite": 1}, None),
    ],
)
def test_a_break_names_the_kind_that_fixes_it(
    kind: str, observed: dict[str, int], expected: DiffKind | None
) -> None:
    assert fixable_by(kind, observed) is expected


def _interval(reversed_: int, level: int, outside: int) -> dict[str, int]:
    return {
        "intervals": 3,
        "reversed": reversed_,
        "level_out_of_range": level,
        "value_outside": outside,
    }


@pytest.mark.parametrize(
    ("observed", "expected"),
    [
        # An interval with its ends reversed also counts its value as outside.
        (_interval(1, 0, 1), DiffKind.F3),
        (_interval(0, 1, 0), DiffKind.F3),
        (_interval(2, 1, 2), DiffKind.F3),
        # A value outside an interval that is the right way round is a finding
        # of the analysis: pointing the ends elsewhere would only hide it.
        (_interval(0, 0, 1), None),
        (_interval(1, 0, 2), None),
        (_interval(0, 1, 1), None),
    ],
)
def test_an_interval_is_fixed_by_f3_only_when_no_value_is_outside_a_sound_interval(
    observed: dict[str, int], expected: DiffKind | None
) -> None:
    assert fixable_by("interval_bounds", observed) is expected
