# V8 bounded delay compensation

V7 left five failures at 0.18 V in the three-sample E20 profile. A one-sample control recovered all five. Compare prediction against the same v7 register pair at the original delay and against a matched physical one-sample model. Keep the released core untouched.

A straight temperature extrapolation misses the rapid duty changes around a step. A full thermal observer needs device parameters. Instead use the measured Q6 increment as the last visible heating slope and correct it for changes in the Q8 duty command. For known latency d = 2 or 3, target time t−1 from the delayed reading y[t]. Add (d−1) times the difference y[t]−y[t−1], plus the sum of u[j]−u[t−d−1] for j from t−d through t−2. The command u[t−1] is still too recent. Use the modeled minimum measurement pulse of one count. One Q6 increment per Q8 duty count approximates the nominal 1 ms heater response across both voltages. This is a design assumption.

Clamp correction to ±384 counts (6 °C), then saturate the estimate to signed 16 bits. Disable for one sample of delay. Refill after reset, disable, fault or an invalid control interval. Keep measured temperature for telemetry, overtemperature and ADC rail checks. The validated delay is a build parameter, never inferred from plant temperature.

Use the v7 C4 settings, gains and gates with new seeds and a 53.5 to 63.5 °C step. No parameter search. Require more primary passes, no regressions, no new faults and recovery of the three-sample failures at 0.18 V before recommending integration. Keep all controls separate.
