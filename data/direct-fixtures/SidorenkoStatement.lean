import Mathlib

/-! Big O Speedrun: the Sidorenko statement (verifier #478). Each block below is a byte-for-byte copy of definitions from a pinned
upstream file, named in the block's marker; nothing is changed. -/

-- source: openai/math 0364b3e0 lean/OAI/Combinatorics/Sidorenko/Orbits.lean, lines 3, 739-740, 742-744
section
namespace OAI
namespace SidorenkoCounterexample
open Module
variable {K E : Type*} [Field K] [AddCommGroup E] [Module K E]
variable (ω : LinearMap.BilinForm K E)
abbrev SymplecticLagrangian := {L : Submodule K E // ω.orthogonal L = L}
end SidorenkoCounterexample
end OAI
end

-- source: openai/math 0364b3e0 lean/OAI/Combinatorics/Sidorenko/Coercivity.lean, lines 3, 530, 532, 534, 537-538
section
namespace OAI
namespace SidorenkoCounterexample
def pairVertices : Fin 33 → Finset (Fin 13) := ![{0,2}, {0,3}, {2,3}, {0,9}, {2,9}, {0,1}, {1,3}, {2,4}, {3,4}, {1,9}, {4,9}, {1,10}, {3,10}, {3,11}, {4,11}, {1,12}, {9,12}, {4,8}, {8,9}, {1,7}, {7,10}, {10,11}, {8,11}, {7,12}, {8,12}, {5,7}, {5,10}, {5,11}, {6,8}, {6,11}, {6,7}, {6,12}, {5,6}]
def pairFace : Fin 33 → Fin 2 → Fin 22 := ![![2, 3], ![0, 2], ![2, 8], ![1, 3], ![3, 9], ![0, 1], ![0, 4], ![8, 9], ![8, 10], ![1, 7], ![9, 12], ![4, 5], ![4, 11], ![10, 11], ![10, 13], ![6, 7], ![7, 21], ![12, 13], ![12, 21], ![5, 6], ![5, 16], ![11, 17], ![13, 19], ![6, 18], ![20, 21], ![14, 16], ![16, 17], ![15, 17], ![19, 20], ![15, 19], ![14, 18], ![18, 20], ![14, 15]]
def faceBit : Fin 22 → Fin 3 → Bool := ![![false, false, false], ![false, true, false], ![false, false, true], ![true, true, false], ![false, false, true], ![false, false, false], ![true, false, false], ![true, true, false], ![true, false, true], ![true, false, false], ![true, true, true], ![true, false, true], ![true, false, true], ![false, true, true], ![false, false, false], ![true, true, false], ![false, true, false], ![true, true, true], ![false, false, true], ![false, true, false], ![false, true, true], ![true, true, true]]
def separationCount (e : Fin 33) : ℕ := (Finset.univ.filter fun b => faceBit (pairFace e 0) b ≠ faceBit (pairFace e 1) b).card
end SidorenkoCounterexample
end OAI
end

-- source: openai/math 0364b3e0 lean/OAI/Combinatorics/Sidorenko/Spans.lean, lines 3, 384-391, 405-406
section
namespace OAI
namespace SidorenkoCounterexample
open Module
open scoped BigOperators
section Containment
variable {K E : Type*} [Field K] [AddCommGroup E] [Module K E]
variable (ω : LinearMap.BilinForm K E)
noncomputable def pairSpaces (L : Fin 13 → SymplecticLagrangian ω) (e : Fin 33) : Submodule K E :=
  (pairVertices e).inf (fun i=>(L i).val)
abbrev PairDimProfile (h : Fin 33 → ℕ) :=
  {L : Fin 13 → SymplecticLagrangian ω // ∀ e,finrank K (pairSpaces ω L e)=h e}
end Containment
end SidorenkoCounterexample
end OAI
end

-- source: openai/math 0364b3e0 lean/OAI/Combinatorics/Sidorenko/Spans.lean, lines 3, 472-478, 556-557, 646-647
section
namespace OAI
namespace SidorenkoCounterexample
open Module
open scoped BigOperators
section Nondirect
variable {K E : Type*} [Field K] [AddCommGroup E] [Module K E]
variable (ω : LinearMap.BilinForm K E)
variable [Fintype K] [Finite E]
abbrev NonDirectPairProfile (h : Fin 33 → ℕ) :=
  {L : PairDimProfile ω h // ¬iSupIndep (pairSpaces ω L.val)}
end Nondirect
end SidorenkoCounterexample
end OAI
end

/-! The Big O Speedrun target for the Sidorenko constant `C`, not a proof of a bound. This part is ours (prepared with assistance from
Claude (Anthropic)); everything above is OpenAI's. -/
namespace BigOSpeedrun.Sidorenko

open Module OAI.SidorenkoCounterexample
open scoped BigOperators

/-- The nondirect residual families, counted together with their center gain, have exponent at most `-D + C`.

`K` is a finite field with `q` elements, `q` odd (`1 + 1 ≠ 0`), and `E` is a symplectic space of dimension `2 * D` over `K`. The
number `h e`, 0 or 2, is the dimension of the intersection on the pair `e`, and it is 0 outside the 28 pairs of separation count 1. The
factor `q ^ (∑ e, h e)` is the center gain. The constant `A D` may depend on `D` only. A smaller `C` is better. `C` is a whole number: with
fractions, one bound for `D ≥ n + 1` would give `n + 1/2`, `n + 1/3` and so on without end. -/
def Bound (C : ℕ) : Prop :=
  ∃ A : ℕ → ℝ, ∀ (K E : Type) [Field K] [Fintype K] [AddCommGroup E] [Module K E] [Finite E]
    (ω : LinearMap.BilinForm K E), (1 + 1 : K) ≠ 0 → ω.IsAlt → ω.Nondegenerate →
    ∀ D : ℕ, 2 * D = finrank K E → C ≤ D →
    ∀ h : Fin 33 → ℕ, (∀ e, h e = 0 ∨ h e = 2) → (∀ e, separationCount e = 1 ∨ h e = 0) →
      (Nat.card (NonDirectPairProfile ω h) : ℝ) * (Fintype.card K : ℝ) ^ (∑ e, h e) ≤
        A D * (Nat.card (SymplecticLagrangian ω) : ℝ) ^ 13 * (Fintype.card K : ℝ) ^ (-(D : ℝ) + C)

end BigOSpeedrun.Sidorenko
