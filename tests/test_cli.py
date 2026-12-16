"""Tests for the HAN 2026 CLI application."""

import pytest
from negmas import make_issue
from negmas.preferences import MappingUtilityFunction
from negmas.sao import AspirationNegotiator, SAOMechanism
from typer.testing import CliRunner

from main import app, calc_scores, generate_random_scenarios, load_scenarios

runner = CliRunner()


class TestGenerateRandomScenarios:
    """Tests for the generate_random_scenarios function."""

    def test_generates_single_scenario(self):
        scenarios = generate_random_scenarios(n_scenarios=1)
        assert len(scenarios) == 1
        assert scenarios[0].outcome_space is not None
        assert len(scenarios[0].ufuns) == 2

    def test_generates_multiple_scenarios(self):
        scenarios = generate_random_scenarios(n_scenarios=3)
        assert len(scenarios) == 3
        for s in scenarios:
            assert s.outcome_space is not None
            assert len(s.ufuns) == 2

    def test_varying_issues(self):
        """Test that scenarios have between 1 and 4 issues."""
        scenarios = generate_random_scenarios(n_scenarios=10)
        issue_counts = [len(s.outcome_space.issues) for s in scenarios]
        assert all(1 <= c <= 4 for c in issue_counts)


class TestCalcScores:
    """The HAN 2026 score is the normalized advantage and nothing else."""

    def _run(self, *types):
        issues = [make_issue(["a", "b"], "x")]
        m = SAOMechanism(issues=issues, n_steps=10)
        for t in types:
            m.add(
                t(),
                ufun=MappingUtilityFunction(
                    {("a",): 0.7, ("b",): 0.1}, issues=issues, reserved_value=0.2
                ),
            )
        return m

    def test_agreement_gives_normalized_advantage(self):
        class A(AspirationNegotiator): ...

        class B(AspirationNegotiator): ...

        m = self._run(A, B)
        m._current_state.agreement = ("a",)
        assert calc_scores(m)["A"] == dict(
            Advantage=pytest.approx(1.0), Score=pytest.approx(1.0)
        )
        m._current_state.agreement = ("b",)
        assert calc_scores(m)["B"]["Score"] == pytest.approx(-0.2)

    def test_no_agreement_gives_zero(self):
        m = self._run(AspirationNegotiator, AspirationNegotiator)
        assert m.agreement is None
        assert all(_["Score"] == 0.0 for _ in calc_scores(m).values())


class TestLoadScenarios:
    """Tests for the load_scenarios function."""

    def test_loads_all_scenarios_when_none(self):
        scenarios = load_scenarios(None)
        assert len(scenarios) > 0

    def test_loads_specific_scenario_by_name(self):
        scenarios = load_scenarios(["Trade"])
        assert len(scenarios) == 1

    def test_loads_multiple_scenarios_by_name(self):
        scenarios = load_scenarios(["Trade", "Island"])
        assert len(scenarios) == 2

    def test_loads_all_scenarios_with_all_keyword(self):
        all_scenarios = load_scenarios(None)
        scenarios_with_all = load_scenarios(["all"])
        assert len(scenarios_with_all) == len(all_scenarios)

    def test_loads_all_scenarios_with_all_keyword_case_insensitive(self):
        all_scenarios = load_scenarios(None)
        scenarios_with_all = load_scenarios(["ALL"])
        assert len(scenarios_with_all) == len(all_scenarios)


class TestRunCommand:
    """Tests for the 'run' command (non-LLM agents, so they run offline)."""

    def test_run_help(self):
        result = runner.invoke(app, ["run", "--help"])
        assert result.exit_code == 0
        assert "Run a single negotiation" in result.stdout

    def test_run_with_scenario(self):
        result = runner.invoke(
            app, ["run", "--scenario", "Trade", "--agent", "examples.nollm.BOANeg", "--steps", "20", "--no-plot", "--no-trace-browser"]
        )
        assert result.exit_code == 0
        assert "Agreement:" in result.stdout

    def test_run_with_generate_scenarios(self):
        result = runner.invoke(
            app, ["run", "--generate-scenario", "--agent", "examples.nollm.BOANeg", "--steps", "20", "--no-plot", "--no-trace-browser"]
        )
        assert result.exit_code == 0
        assert "Generated " in result.stdout and " scenario" in result.stdout
        assert "Agreement:" in result.stdout

    def test_run_with_opponent(self):
        result = runner.invoke(
            app,
            [
                "run",
                "--scenario",
                "Trade",
                "--opponent",
                "negmas.sao.BoulwareTBNegotiator",
                "--agent",
                "examples.nollm.BOANeg",
                "--steps",
                "20",
                "--no-plot",
                "--no-trace-browser",
            ],
        )
        assert result.exit_code == 0
        assert "Agreement:" in result.stdout

    def test_run_with_verbose(self):
        result = runner.invoke(
            app, ["run", "--scenario", "Trade", "--verbose", "--agent", "examples.nollm.BOANeg", "--steps", "20", "--no-plot", "--no-trace-browser"]
        )
        assert result.exit_code == 0


class TestTournamentCommand:
    """Tests for the 'tournament' command."""

    def test_tournament_help(self):
        result = runner.invoke(app, ["tournament", "--help"])
        assert result.exit_code == 0
        assert "Run a complete tournament" in result.stdout

    def test_tournament_with_single_scenario(self):
        result = runner.invoke(
            app,
            [
                "tournament",
                "--scenario",
                "Trade",
                "--competitor",
                "negmas.sao.BoulwareTBNegotiator",
                "--competitor",
                "examples.nollm.BOANeg",
            ],
        )
        assert result.exit_code == 0
        assert "Tournament Results" in result.stdout

    def test_tournament_with_generate_scenarios(self):
        result = runner.invoke(
            app,
            [
                "tournament",
                "--generate-scenarios",
                "2",
                "--competitor",
                "negmas.sao.BoulwareTBNegotiator",
                "--competitor",
                "examples.nollm.BOANeg",
            ],
        )
        assert result.exit_code == 0
        assert "Generated 2 scenarios" in result.stdout
        assert "Tournament Results" in result.stdout

    def test_tournament_combines_scenarios_and_generated(self):
        result = runner.invoke(
            app,
            [
                "tournament",
                "--scenario",
                "Trade",
                "--generate-scenarios",
                "1",
                "--competitor",
                "negmas.sao.BoulwareTBNegotiator",
                "--competitor",
                "examples.nollm.BOANeg",
            ],
        )
        assert result.exit_code == 0
        assert "Generated 1 scenarios" in result.stdout
        assert "Running tournament with 2 scenarios" in result.stdout
        assert "Tournament Results" in result.stdout
