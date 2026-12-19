import Mathlib

/-! The Big O Speedrun union-closed target, not a proof of a frequency bound.
Lines 10-19 are lines 34-41 and the closing `end` (line 227) of FormalConjectures/Wikipedia/UnionClosed.lean in
google-deepmind/formal-conjectures at 836bc68103eb087a7f5c480da2d3be9f6392c6ff (Apache-2.0, Copyright 2025 The Formal
Conjectures Authors), with the namespace `UnionClosed` renamed to `BigOSpeedrun.UnionClosed`. The verifier appends the
target `Race.bound`: that file's `union_closed.variants.yu` with Yu's constant `0.38234` replaced by the submitted
rational. -/

open Finset

variable {n : Type*} [DecidableEq n] {A : Finset (Finset n)}

namespace BigOSpeedrun.UnionClosed

abbrev IsUnionClosed (A : Finset (Finset n)) : Prop :=
  ∀ᵉ (X ∈ A) (Y ∈ A), X ∪ Y ∈ A

end BigOSpeedrun.UnionClosed
