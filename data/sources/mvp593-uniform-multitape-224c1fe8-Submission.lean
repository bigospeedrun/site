/- Copyright (c) 2026 Max Petersen (@mvp593). Apache-2.0; see LICENSE and NOTICE. -/
import AdaptiveMultiplierWorkDraftWiringTail

/-- The sharp worst-case integer-multiplication bound: one fixed finite-alphabet
Turing machine, worst-case halting time at most
`C * n * (1 + log n)^(1/2) * exp (C * sharpPenalty (log (1 + log n)))`
with `sharpPenalty x = x^(5/6) * (log x)^(1/3)`, exact halting times attained,
and linear space. See `SharpSpec.lean` (in the `Intmult` library, module
`SharpSpec`) for the literal statement. -/
theorem sharp_bound : OAI.Computability.NearSquareRoot.SharpWorstCaseSpec :=
  AdaptiveTape.MultiplierWorkDraft.adaptiveMultiplier_sharp

/-- The same bound in the uniform exponent form: worst-case time at most
`n * (1 + log n)^(1/2 + δ n)` for some `δ → 0`. -/
theorem uniform_bound : OAI.Computability.NearSquareRoot.UniformWorstCaseSpec :=
  AdaptiveTape.MultiplierWorkDraft.adaptiveMultiplier_pinned_comparator

namespace Race

theorem bound : OAI.Computability.NearSquareRoot.SharpWorstCaseSpec :=
  AdaptiveTape.MultiplierWorkDraft.adaptiveMultiplier_sharp

end Race

#print axioms sharp_bound
#print axioms uniform_bound
#print axioms Race.bound
/- Copyright (c) 2026 Max Petersen (@mvp593). Apache-2.0; see LICENSE and NOTICE. -/
