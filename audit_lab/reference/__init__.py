"""Independent reference oracles for the QuantLab audit.

Rules: no import of ``quantlab`` and no numpy. Arithmetic is exact (``fractions.Fraction``)
or ``math.fsum``. Each oracle is a deliberately naive restatement of the mathematics, not
of the production algorithm. Agreement with production is evidence; a shared bug would
need the same mistake in two unrelated formulations.
"""
