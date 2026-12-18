"""Integer reference for the v8 causal delay compensator."""

from src.control.fixed_point import sat


class Predictor:
    def __init__(self, delay):
        if delay not in (1, 2, 3):
            raise ValueError("delay must be one to three samples")
        self.delay = delay
        self.history = []
        self.previous = 0

    def sample(self, measured, prior_duty, valid=True):
        """Consume Q6 feedback and the previous interval's commanded Q8 duty."""
        if not valid:
            self.history.clear()
            return measured
        correction = 0
        if len(self.history) == 3:
            n = self.delay - 1
            past = self.history[2 - n :]
            correction = n * (measured - self.previous)
            correction += sum(u - past[0] for u in past[1:])
        self.previous = measured
        self.history = self.history[-2:] + [max(1, prior_duty)]
        return sat(measured + max(-384, min(384, correction)), 16)
