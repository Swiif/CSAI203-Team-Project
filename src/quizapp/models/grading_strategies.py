from abc import ABC, abstractmethod


class GradingStrategy(ABC):
    """Base strategy that defines how a single question is scored."""

    @abstractmethod
    def score_question(
        self,
        student_answer: str | None,
        correct_answer: str,
        points: float,
    ) -> float:
        pass


class StandardGrading(GradingStrategy):
    """Right = full points; wrong or blank = 0."""

    def score_question(
        self,
        student_answer: str | None,
        correct_answer: str,
        points: float,
    ) -> float:
        if student_answer is None or student_answer == "":
            return 0.0
        if student_answer == correct_answer:
            return float(points)
        return 0.0


class NegativeMarking(GradingStrategy):
    """Right = full points; wrong = -25% of points; blank = 0."""

    def score_question(
        self,
        student_answer: str | None,
        correct_answer: str,
        points: float,
    ) -> float:
        if student_answer is None or student_answer == "":
            return 0.0
        if student_answer == correct_answer:
            return float(points)
        return -0.25 * float(points)


STRATEGIES: dict[str, type[GradingStrategy]] = {
    "standard": StandardGrading,
    "negative": NegativeMarking,
}


def get_strategy(policy: str | None = "standard") -> GradingStrategy:
    """Factory function that returns the matching grading strategy."""
    key = policy or "standard"
    strategy_cls = STRATEGIES.get(key)
    if strategy_cls is None:
        raise ValueError(f"Unknown grading policy: {policy}")
    return strategy_cls()
