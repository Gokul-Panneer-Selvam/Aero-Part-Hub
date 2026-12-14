"""Profile-based synthetic data generator for development, testing and authorised staging. Run it with `python -m cli seed`.

config -> fixtures (curated, static) -> catalogue / accounts / commerce (domain generators) -> persist (batched, insert-if-missing)
-> validate (integrity checks) ; safety guards every run ; reset removes only what the generator created.
"""
