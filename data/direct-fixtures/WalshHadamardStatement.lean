import Mathlib

/-! The Big O Speedrun target for the Walsh-Hadamard transform in depth two, not a proof of a bound.
The verifier appends the target `Race.bound : BigOSpeedrun.WalshHadamard.Bound (p / q)`. -/

namespace BigOSpeedrun.WalshHadamard

/-- The Walsh-Hadamard matrix of size `N = 2 ^ n`. Rows and columns are strings of `n` bits, and the entry in row `x`
and column `y` is `(-1) ^ (x · y)`, where `x · y` counts the places where both strings have a 1. -/
def hadamard (R : Type) [CommRing R] (n : ℕ) : Matrix (Fin n → Bool) (Fin n → Bool) R :=
  fun x y => (-1) ^ (Finset.univ.filter fun i => x i = true ∧ y i = true).card

/-- The number of nonzero entries of a matrix. Every matrix below has finitely many entries. -/
noncomputable def nonzeros {R ι κ : Type} [Zero R] (M : Matrix ι κ R) : ℕ :=
  Set.ncard {p : ι × κ | M p.1 p.2 ≠ 0}

/-- The Walsh-Hadamard matrix of size `2 ^ n` is a product `A * B` of two matrices over `R` with at most `w` nonzero
entries in total. The inner size `r` is free. -/
def DepthTwo (R : Type) [CommRing R] (n w : ℕ) : Prop :=
  ∃ (r : ℕ) (A : Matrix (Fin n → Bool) (Fin r) R) (B : Matrix (Fin r) (Fin n → Bool) R),
    A * B = hadamard R n ∧ nonzeros A + nonzeros B ≤ w

/-- One constant `C` such that, for every `n`, at most `C * N ^ a` nonzero entries are enough, with `N = 2 ^ n`. -/
def BoundOver (R : Type) [CommRing R] (a : ℚ) : Prop :=
  ∃ C : ℝ, ∀ n : ℕ, ∃ w : ℕ, DepthTwo R n w ∧ (w : ℝ) ≤ C * ((2 : ℝ) ^ n) ^ (a : ℝ)

/-- The bound of the board: the entries may be any complex numbers. -/
def Bound (a : ℚ) : Prop := BoundOver ℂ a

end BigOSpeedrun.WalshHadamard
