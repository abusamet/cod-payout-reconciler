# Contributing

Thanks for helping F-commerce sellers get paid correctly.

1. Fork, branch, and keep changes focused.
2. Zero runtime dependencies is a feature — please keep it that way.
3. Add tests for every behaviour change: `python -m unittest discover -s tests`
4. Money is `Decimal`, never `float`. Sample data must be obviously fictional.
5. Do not add courier rate tables as facts; rates change and are negotiated.
   Expected charges always come from the seller's own input.
