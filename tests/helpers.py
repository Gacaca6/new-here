class Scripted:
    """Stands in for the AI model: gives prepared answers in order, through the same checks."""

    def __init__(self, *answers):
        self.answers, self.calls, self.refused, self.seen = list(answers), 0, [], []

    def ask(self, system, user, check):
        self.seen.append((system, user))
        while self.answers:
            self.calls += 1
            try:
                return check(self.answers.pop(0))
            except (ValueError, TypeError, KeyError) as wrong:
                self.refused.append(str(wrong))
        raise ValueError(f"No usable answer. {self.refused}")
