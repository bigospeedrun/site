import Mathlib

/-! Big O Speedrun: the contingency-tables statement (verifier #321). Each block below is a byte-for-byte copy of
declarations from a pinned upstream file, named in the block's marker; nothing is changed. -/

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Model.lean, lines 6, 16, 18, 20, 22-24, 26-27, 38-41, 43-45, 47-55, 57-58, 80, 82, 84-89, 91-143, 145-148, 150, 152, 154
section
namespace OAI
namespace ContingencyTables
open Finset
variable {I J : Type*} [Fintype I] [Fintype J]
/-- The row and column equations in both papers. -/
def HasMargins (X : I → J → ℕ) (r : I → ℕ) (c : J → ℕ) : Prop :=
  (∀ i, ∑ j, X i j = r i) ∧ (∀ j, ∑ i, X i j = c j)
/-- Unrestricted nonnegative integer tables with the specified margins. -/
def Table (r : I → ℕ) (c : J → ℕ) := {X : I → J → ℕ // HasMargins X r c}
theorem entry_le_row {X : I → J → ℕ} {r : I → ℕ} {c : J → ℕ}
    (h : HasMargins X r c) (i : I) (j : J) : X i j ≤ r i := by
  rw [← h.1 i]
  exact single_le_sum (fun _ _ => Nat.zero_le _) (mem_univ j)
theorem entry_le_total {X : I → J → ℕ} {r : I → ℕ} {c : J → ℕ}
    (h : HasMargins X r c) (i : I) (j : J) : X i j ≤ ∑ i, r i :=
  (entry_le_row h i j).trans (single_le_sum (fun _ _ => Nat.zero_le _) (mem_univ i))
/-- Binary margins may be large, but the feasible set is finite. -/
instance table_finite (r : I → ℕ) (c : J → ℕ) : Finite (Table r c) := by
  let encode : Table r c → I → J → Fin ((∑ i, r i) + 1) :=
    fun X i j => ⟨X.val i j, Nat.lt_succ_of_le (entry_le_total X.property i j)⟩
  apply Finite.of_injective encode
  intro X Y h
  apply Subtype.ext
  funext i j
  exact congrArg Fin.val (congrFun (congrFun h i) j)
noncomputable instance table_fintype (r : I → ℕ) (c : J → ℕ) : Fintype (Table r c) :=
  Fintype.ofFinite _
section Existence
variable [DecidableEq I] [DecidableEq J]
theorem sum_decrease_one (r : I → ℕ) (i : I) (hi : 0 < r i) :
    (∑ k, Function.update r i (r i - 1) k) + 1 = ∑ k, r k := by
  rw [sum_update_of_mem (mem_univ i)]
  have hsum := sum_erase_add (univ : Finset I) r (mem_univ i)
  simp only [sdiff_singleton_eq_erase] at *
  omega
/-- Equal total nonnegative margins always admit an unrestricted table.
The proof removes one unit at a positive row and a positive column.
It is an existence argument; no polynomial runtime is asserted here. -/
theorem exists_table (r : I → ℕ) (c : J → ℕ) (htotal : ∑ i, r i = ∑ j, c j) :
    ∃ X, HasMargins X r c := by
  suffices ∀ N (r : I → ℕ) (c : J → ℕ),
      (∑ i, r i) = N → (∑ j, c j) = N → ∃ X, HasMargins X r c by
    exact this _ r c rfl htotal.symm
  intro N
  induction N with
  | zero =>
    intro r c hr hc
    refine ⟨fun _ _ => 0, ?_, ?_⟩
    · intro i
      have hri := single_le_sum (f := r) (fun _ _ => Nat.zero_le _) (mem_univ i)
      rw [hr] at hri
      simpa using (Nat.eq_zero_of_le_zero hri).symm
    · intro j
      have hcj := single_le_sum (f := c) (fun _ _ => Nat.zero_le _) (mem_univ j)
      rw [hc] at hcj
      simpa using (Nat.eq_zero_of_le_zero hcj).symm
  | succ N ih =>
    intro r c hr hc
    obtain ⟨i₀, _, hi₀⟩ := exists_ne_zero_of_sum_ne_zero
      (s := (univ : Finset I)) (f := r) (by rw [hr]; exact Nat.succ_ne_zero _)
    obtain ⟨j₀, _, hj₀⟩ := exists_ne_zero_of_sum_ne_zero
      (s := (univ : Finset J)) (f := c) (by rw [hc]; exact Nat.succ_ne_zero _)
    let r' := Function.update r i₀ (r i₀ - 1)
    let c' := Function.update c j₀ (c j₀ - 1)
    have hr' : ∑ i, r' i = N := by
      have h := sum_decrease_one r i₀ (Nat.pos_of_ne_zero hi₀)
      dsimp [r']
      omega
    have hc' : ∑ j, c' j = N := by
      have h := sum_decrease_one c j₀ (Nat.pos_of_ne_zero hj₀)
      dsimp [c']
      omega
    obtain ⟨X, hXr, hXc⟩ := ih r' c' hr' hc'
    refine ⟨fun i j => X i j + if i = i₀ ∧ j = j₀ then 1 else 0, ?_, ?_⟩
    · intro i
      rw [sum_add_distrib, hXr i]
      by_cases hi : i = i₀
      · subst i
        simp only [true_and, sum_ite_eq', mem_univ, ite_true, r', Function.update_self]
        omega
      · simp [hi, r']
    · intro j
      rw [sum_add_distrib, hXc j]
      by_cases hj : j = j₀
      · subst j
        simp only [and_true, sum_ite_eq', mem_univ, ite_true, c', Function.update_self]
        omega
      · simp [hj, c']
theorem table_nonempty (r : I → ℕ) (c : J → ℕ) (htotal : ∑ i, r i = ∑ j, c j) :
    Nonempty (Table r c) := by
  obtain ⟨X, hX⟩ := exists_table r c htotal
  exact ⟨⟨X, hX⟩⟩
end Existence
end ContingencyTables
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/MatroidCounting/CommonBases.lean, lines 3, 5, 7, 128-129, 131, 4871, 4873-4881, 4883-4884, 4886-4888, 5269, 5271-5288, 5307, 5443-5444, 5461-5462, 5478, 7113, 7185, 7573, 7639, 8943-8944, 9019, 10227, 10388, 10594, 10679, 10846, 11008, 11069, 11438, 11501, 11857, 11892, 12517, 13389, 14717, 14807, 26089, 26091, 26126
section
namespace OAI
namespace CommonBasesFPRAS
section
section
open scoped RealInnerProductSpace BigOperators Matrix
variable {V : Type*} [AddCommGroup V] [Module ℝ V]
open scoped BigOperators Classical
structure FiniteChain (X : Type*) [Fintype X] where
  P : X → X → ℝ
  π : X → ℝ
  positive : ∀ x, 0 < π x
  normalized : ∑ x, π x = 1
  nonnegative : ∀ x y, 0 ≤ P x y
  stochastic : ∀ x, ∑ y, P x y = 1
  reversible : ∀ x y, π x*P x y = π y*P y x
  lazy : ∀ x, 1/2 ≤ P x x
namespace FiniteChain
variable {X : Type*} [sectionInstance56 : Fintype X] (C : FiniteChain X)
noncomputable def inner (f g : X → ℝ) : ℝ := ∑ x, C.π x*f x*g x
noncomputable def apply (f : X → ℝ) (x : X) : ℝ := ∑ y, C.P x y*f y
noncomputable def energy (f : X → ℝ) : ℝ := C.inner f (fun x => f x-C.apply f x)
variable [DecidableEq X]
noncomputable def ofMoves (π : X → ℝ) (m : X → X → ℝ)
    (hπ : ∀ x,0 < π x) (hπsum : ∑ x,π x = 1)
    (hm : ∀ x y,0 ≤ m x y) (hrow : ∀ x,∑ y,m x y ≤ 1/2)
    (hrev : ∀ x y,π x*m x y = π y*m y x) : FiniteChain X where
  P x y := m x y+if x=y then 1-∑ z,m x z else 0
  π := π
  positive := hπ
  normalized := hπsum
  nonnegative x y := by
    split_ifs
    · linarith [hm x y,hrow x]
    · simpa using hm x y
  stochastic x := by simp [Finset.sum_add_distrib]
  reversible x y := by
    by_cases h : x=y
    · subst y; rfl
    · simp [h,Ne.symm h,hrev]
  lazy x := by simp only [ite_true]; linarith [hm x x,hrow x]
end FiniteChain
namespace FiniteChain
variable {X : Type*} [Fintype X] (C : FiniteChain X)
noncomputable def mean (f : X → ℝ) : ℝ := ∑ x,C.π x*f x
noncomputable def variance (f : X → ℝ) : ℝ := C.inner (fun x => f x-C.mean f) (fun x => f x-C.mean f)
end FiniteChain
open Set
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped BigOperators Classical
variable (n : ℕ) (hn : 0<n) (M₁ M₂ : Matroid (Fin n)) (N L : ℕ)
end
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped Classical
open scoped Classical
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped BigOperators Classical
open scoped Classical
variable {k n : ℕ}
end
end CommonBasesFPRAS
open CommonBasesFPRAS
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/FactorialSignatures.lean, lines 3, 15, 17-19, 36, 228, 554, 556
section
namespace OAI
namespace ContingencyTables.FactorialSignatures
open scoped BigOperators Classical Matrix
open LinearMap (BilinForm)
open CommonBasesFPRAS
variable {G : Type*} [Fintype G] [DecidableEq G]
def removeOne (n : G → ℕ) (u : G) : G → ℕ := fun v => n v - if v = u then 1 else 0
end ContingencyTables.FactorialSignatures
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/BalancedBox.lean, lines 3, 13, 15-16, 18, 20, 80, 82
section
namespace OAI
namespace ContingencyTables.BalancedBox
open scoped BigOperators Classical Matrix
open CommonBasesFPRAS FactorialSignatures
variable {I : Type*} [Fintype I] [DecidableEq I]
def InBox (m z : I → ℕ) : Prop := ∀ i, z i ≤ m i
end ContingencyTables.BalancedBox
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Rooted/LargePairEnumeration.lean, lines 4, 14, 16-17, 19, 121, 123, 125, 164, 166
section
namespace OAI
namespace ContingencyTables.LargePairEnumeration
open scoped BigOperators Classical
universe u
variable {C : Type*}
@[reducible] def SmallView (small : C → Bool) := {c : C // small c=true}×Bool
@[reducible] def LargeCell (small : C → Bool) := {c : C // small c=false}
end ContingencyTables.LargePairEnumeration
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/ProductIntegerSignature.lean, lines 4, 15, 17-18, 20, 22-23, 166, 168
section
namespace OAI
namespace ContingencyTables.ProductIntegerSignature
open scoped BigOperators Classical Matrix
open CommonBasesFPRAS FactorialSignatures
variable {I G : Type*} [Fintype I] [Fintype G]
noncomputable def lineTotal (line : I → G) (z : I → ℕ) (g : G) : ℕ :=
  ∑ i, if line i = g then z i else 0
end ContingencyTables.ProductIntegerSignature
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/NestedProductSignature.lean, lines 3, 14, 16-17, 19, 81-82, 246, 248
section
namespace OAI
namespace ContingencyTables.NestedProductSignature
open scoped BigOperators Classical Matrix
open CommonBasesFPRAS FactorialSignatures ProductIntegerSignature
variable {I G : Type*} [Fintype I] [Fintype G]
noncomputable def smallTotal (line : I → G) (inner : I → Bool) (z : I → ℕ) (g : G) : ℕ :=
  lineTotal (fun i => (line i,inner i)) z (g,true)
end ContingencyTables.NestedProductSignature
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/NestedPenaltyApplication.lean, lines 8, 19, 21-23, 25, 27-30, 38-40, 89, 213, 215
section
namespace OAI
namespace ContingencyTables.NestedPenaltyApplication
open scoped BigOperators Classical Matrix Topology
open Filter CommonBasesFPRAS FactorialSignatures ProductIntegerSignature
open NestedProductSignature BalancedBox
variable {C G : Type*} [Fintype C] [Fintype G]
noncomputable def penalty (line : C → G) (inner : C → Bool)
    (offset slope smallOffset smallSlope : G → ℝ) (z : C → ℕ) : ℝ :=
  (∑ g, |offset g+(lineTotal line z g:ℝ)*slope g|)+
    ∑ g, max (smallOffset g+(smallTotal line inner z g:ℝ)*smallSlope g) 0
noncomputable def hardWeight (line : C → G) (inner : C → Bool)
    (offset slope smallOffset smallSlope : G → ℝ) (z : C → ℕ) : ℝ :=
  if penalty line inner offset slope smallOffset smallSlope z=0 then 1 else 0
variable {I : Type*} [Fintype I]
end ContingencyTables.NestedPenaltyApplication
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/RowColumnPenalties.lean, lines 4, 15, 17-19, 21, 23, 25, 27-29, 31-33, 35-36, 38, 40-42, 44-48, 50-52, 54-58, 60-64, 66-74, 76-88, 90-96, 98-107, 109-116, 118-130, 132-147, 149-154, 156-221, 223, 225
section
namespace OAI
namespace ContingencyTables.RowColumnPenalties
open scoped BigOperators Classical Matrix
open CommonBasesFPRAS ProductIntegerSignature NestedProductSignature
open NestedPenaltyApplication BalancedBox
variable {I J : Type*} [Fintype I] [Fintype J]
def cellLine (u : (I × J) × Bool) : I ⊕ J := if u.2 then .inr u.1.2 else .inl u.1.1
def smallCoordinate (small : I → J → Bool) (u : (I × J) × Bool) : Bool := small u.1.1 u.1.2
def rowView (z : ((I × J) × Bool) → ℕ) (i : I) (j : J) : ℕ := z ((i,j),false)
def columnView (B : I → J → ℕ) (z : ((I × J) × Bool) → ℕ) (i : I) (j : J) : ℕ :=
  B i j-z ((i,j),true)
noncomputable def columnCapacity (B : I → J → ℕ) (j : J) : ℕ := ∑ i, B i j
noncomputable def smallColumnCapacity (small : I → J → Bool) (B : I → J → ℕ) (j : J) : ℕ :=
  ∑ i, if small i j then B i j else 0
noncomputable def fullOffset (B : I → J → ℕ) (rbar : I → ℕ) (cbar : J → ℕ) : I ⊕ J → ℝ :=
  Sum.elim (fun i => -(rbar i:ℝ)) (fun j => (columnCapacity B j:ℝ)-cbar j)
def viewSlope : I ⊕ J → ℝ := Sum.elim (fun _ => 1) (fun _ => -1)
noncomputable def smallOffset (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) : I ⊕ J → ℝ :=
  Sum.elim (fun i => -(r i:ℝ)) (fun j => (smallColumnCapacity small B j:ℝ)-c j)
lemma lineTotal_row (z : ((I × J) × Bool) → ℕ) (i : I) :
    lineTotal cellLine z (.inl i)=∑ j, rowView z i j := by
  simp [lineTotal,cellLine,Fintype.sum_prod_type,rowView]
  rw [Finset.sum_comm]
  simp
lemma lineTotal_column (z : ((I × J) × Bool) → ℕ) (j : J) :
    lineTotal cellLine z (.inr j)=∑ i, z ((i,j),true) := by
  simp [lineTotal,cellLine,Fintype.sum_prod_type]
lemma smallTotal_row (small : I → J → Bool) (z : ((I × J) × Bool) → ℕ) (i : I) :
    smallTotal cellLine (smallCoordinate small) z (.inl i)=
      ∑ j, if small i j then rowView z i j else 0 := by
  simp [smallTotal,lineTotal,cellLine,smallCoordinate,Fintype.sum_prod_type,rowView,
    ite_and]
lemma smallTotal_column (small : I → J → Bool) (z : ((I × J) × Bool) → ℕ) (j : J) :
    smallTotal cellLine (smallCoordinate small) z (.inr j)=
      ∑ i, if small i j then z ((i,j),true) else 0 := by
  simp [smallTotal,lineTotal,cellLine,smallCoordinate,Fintype.sum_prod_type,
    ite_and]
omit [Fintype J] in
lemma columnViews_add (B : I → J → ℕ) (z : ((I × J) × Bool) → ℕ)
    (hz : InBox (fun u => B u.1.1 u.1.2) z) (j : J) :
    (∑ i, columnView B z i j)+(∑ i, z ((i,j),true))=columnCapacity B j := by
  unfold columnView columnCapacity
  rw [← Finset.sum_add_distrib]
  apply Finset.sum_congr rfl
  intro i _
  exact Nat.sub_add_cancel (hz ((i,j),true))
omit [Fintype J] in
lemma smallColumnViews_add (small : I → J → Bool) (B : I → J → ℕ)
    (z : ((I × J) × Bool) → ℕ) (hz : InBox (fun u => B u.1.1 u.1.2) z) (j : J) :
    (∑ i, if small i j then columnView B z i j else 0)+
      (∑ i, if small i j then z ((i,j),true) else 0)=smallColumnCapacity small B j := by
  unfold columnView smallColumnCapacity
  rw [← Finset.sum_add_distrib]
  apply Finset.sum_congr rfl
  intro i _
  cases hs : small i j
  · simp
  · simp only [ite_true]
    exact Nat.sub_add_cancel (hz ((i,j),true))
lemma full_affine_row (B : I → J → ℕ) (rbar : I → ℕ) (cbar : J → ℕ)
    (z : ((I × J) × Bool) → ℕ) (i : I) :
    fullOffset B rbar cbar (.inl i)+(lineTotal cellLine z (.inl i):ℝ)*viewSlope (I := I) (J := J) (.inl i) =
      ((∑ j, rowView z i j):ℝ)-rbar i := by
  rw [lineTotal_row]
  simp [fullOffset,viewSlope]
  ring
lemma full_affine_column (B : I → J → ℕ) (rbar : I → ℕ) (cbar : J → ℕ)
    (z : ((I × J) × Bool) → ℕ) (hz : InBox (fun u => B u.1.1 u.1.2) z) (j : J) :
    fullOffset B rbar cbar (.inr j)+(lineTotal cellLine z (.inr j):ℝ)*viewSlope (I := I) (J := J) (.inr j) =
      ((∑ i, columnView B z i j):ℝ)-cbar j := by
  have h : ((∑ i, columnView B z i j):ℝ)+((∑ i, z ((i,j),true)):ℝ)=columnCapacity B j := by
    exact_mod_cast columnViews_add B z hz j
  rw [lineTotal_column]
  simp only [fullOffset,viewSlope,Sum.elim_inr,mul_neg_one]
  push_cast
  linarith
lemma small_affine_row (small : I → J → Bool) (B : I → J → ℕ) (r : I → ℕ) (c : J → ℕ)
    (z : ((I × J) × Bool) → ℕ) (i : I) :
    smallOffset small B r c (.inl i)+
      (smallTotal cellLine (smallCoordinate small) z (.inl i):ℝ)*viewSlope (I := I) (J := J) (.inl i) =
      ((∑ j, if small i j then rowView z i j else 0):ℝ)-r i := by
  rw [smallTotal_row]
  simp [smallOffset,viewSlope]
  ring
lemma small_affine_column (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (z : ((I × J) × Bool) → ℕ)
    (hz : InBox (fun u => B u.1.1 u.1.2) z) (j : J) :
    smallOffset small B r c (.inr j)+
      (smallTotal cellLine (smallCoordinate small) z (.inr j):ℝ)*viewSlope (I := I) (J := J) (.inr j) =
      ((∑ i, if small i j then columnView B z i j else 0):ℝ)-c j := by
  have h : ((∑ i, if small i j then columnView B z i j else 0):ℝ)+
      ((∑ i, if small i j then z ((i,j),true) else 0):ℝ)=smallColumnCapacity small B j := by
    exact_mod_cast smallColumnViews_add small B z hz j
  rw [smallTotal_column]
  simp only [smallOffset,viewSlope,Sum.elim_inr,mul_neg_one]
  push_cast
  linarith
/-- This is exactly the manuscript's full row/column deviation plus its
small residual violation penalty, on the actual doubled physical box. -/
theorem penalty_eq (small : I → J → Bool) (B : I → J → ℕ)
    (r cR : I → ℕ) (c cC : J → ℕ) (z : ((I × J) × Bool) → ℕ)
    (hz : InBox (fun u => B u.1.1 u.1.2) z) :
    penalty cellLine (smallCoordinate small) (fullOffset B cR cC) viewSlope
      (smallOffset small B r c) viewSlope z =
      (∑ i, |((∑ j, rowView z i j):ℝ)-cR i|)+
      (∑ j, |((∑ i, columnView B z i j):ℝ)-cC j|)+
      (∑ i, max (((∑ j, if small i j then rowView z i j else 0):ℝ)-r i) 0)+
      (∑ j, max (((∑ i, if small i j then columnView B z i j else 0):ℝ)-c j) 0) := by
  unfold penalty
  rw [Fintype.sum_sum_type,Fintype.sum_sum_type]
  simp_rw [full_affine_row,full_affine_column B cR cC z hz,
    small_affine_row,small_affine_column small B r c z hz]
  ring
def FullConditions (small : I → J → Bool) (B : I → J → ℕ)
    (r rbar : I → ℕ) (c cbar : J → ℕ) (z : ((I × J) × Bool) → ℕ) : Prop :=
  (∀ i, ∑ j, rowView z i j=rbar i) ∧
    (∀ j, ∑ i, columnView B z i j=cbar j) ∧
    (∀ i, (∑ j, if small i j then rowView z i j else 0) ≤ r i) ∧
    (∀ j, (∑ i, if small i j then columnView B z i j else 0) ≤ c j)
/-- Zero penalty means precisely the enlarged full margins and
nonnegative original residuals, even for unbalanced defect profiles. -/
theorem penalty_zero_iff (small : I → J → Bool) (B : I → J → ℕ)
    (r rbar : I → ℕ) (c cbar : J → ℕ) (z : ((I × J) × Bool) → ℕ)
    (hz : InBox (fun u => B u.1.1 u.1.2) z) :
    penalty cellLine (smallCoordinate small) (fullOffset B rbar cbar) viewSlope
      (smallOffset small B r c) viewSlope z=0 ↔ FullConditions small B r rbar c cbar z := by
  rw [penalty_eq small B r rbar c cbar z hz]
  let a : I → ℝ := fun i => |((∑ j, rowView z i j):ℝ)-rbar i|
  let b : J → ℝ := fun j => |((∑ i, columnView B z i j):ℝ)-cbar j|
  let e : I → ℝ := fun i => max (((∑ j, if small i j then rowView z i j else 0):ℝ)-r i) 0
  let f : J → ℝ := fun j => max (((∑ i, if small i j then columnView B z i j else 0):ℝ)-c j) 0
  have ha : ∀ i, 0 ≤ a i := fun _ => abs_nonneg _
  have hb : ∀ j, 0 ≤ b j := fun _ => abs_nonneg _
  have he : ∀ i, 0 ≤ e i := fun _ => le_max_right _ _
  have hf : ∀ j, 0 ≤ f j := fun _ => le_max_right _ _
  change (∑ i, a i)+(∑ j, b j)+(∑ i, e i)+(∑ j, f j)=0 ↔ _
  constructor
  · intro hzero
    have hsa : 0 ≤ ∑ i, a i := Finset.sum_nonneg (fun i _ => ha i)
    have hsb : 0 ≤ ∑ j, b j := Finset.sum_nonneg (fun j _ => hb j)
    have hse : 0 ≤ ∑ i, e i := Finset.sum_nonneg (fun i _ => he i)
    have hsf : 0 ≤ ∑ j, f j := Finset.sum_nonneg (fun j _ => hf j)
    refine ⟨?_,?_,?_,?_⟩
    · intro i
      have hi := Finset.single_le_sum (fun k _ => ha k) (Finset.mem_univ i)
      have hzabs : a i=0 := by linarith [ha i]
      have hiReal := sub_eq_zero.mp (abs_eq_zero.mp hzabs)
      exact_mod_cast hiReal
    · intro j
      have hj := Finset.single_le_sum (fun k _ => hb k) (Finset.mem_univ j)
      have hzabs : b j=0 := by linarith [hb j]
      have hjReal := sub_eq_zero.mp (abs_eq_zero.mp hzabs)
      exact_mod_cast hjReal
    · intro i
      have hi := Finset.single_le_sum (fun k _ => he k) (Finset.mem_univ i)
      have ht : (((∑ j, if small i j then rowView z i j else 0):ℝ)-r i) ≤ 0 := by
        have hm := le_max_left (((∑ j, if small i j then rowView z i j else 0):ℝ)-r i) 0
        change _ ≤ e i at hm
        linarith
      exact_mod_cast (sub_nonpos.mp ht)
    · intro j
      have hj := Finset.single_le_sum (fun k _ => hf k) (Finset.mem_univ j)
      have ht : (((∑ i, if small i j then columnView B z i j else 0):ℝ)-c j) ≤ 0 := by
        have hm := le_max_left (((∑ i, if small i j then columnView B z i j else 0):ℝ)-c j) 0
        change _ ≤ f j at hm
        linarith
      exact_mod_cast (sub_nonpos.mp ht)
  · rintro ⟨hr,hc,hsr,hsc⟩
    have haz : ∀ i, a i=0 := by
      intro i
      have hh : ((∑ j, rowView z i j):ℝ)=rbar i := by exact_mod_cast hr i
      exact abs_eq_zero.mpr (sub_eq_zero.mpr hh)
    have hbz : ∀ j, b j=0 := by
      intro j
      have hh : ((∑ i, columnView B z i j):ℝ)=cbar j := by exact_mod_cast hc j
      exact abs_eq_zero.mpr (sub_eq_zero.mpr hh)
    have hez : ∀ i, e i=0 := by
      intro i
      apply max_eq_right
      exact sub_nonpos.mpr (by exact_mod_cast hsr i)
    have hfz : ∀ j, f j=0 := by
      intro j
      apply max_eq_right
      exact sub_nonpos.mpr (by exact_mod_cast hsc j)
    simp only [haz,hbz,hez,hfz,Finset.sum_const_zero,add_zero]
end ContingencyTables.RowColumnPenalties
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PaddedCompletions.lean, lines 3, 14, 16-17, 19, 21-22, 24-25, 27-28, 30-31, 33-35, 37-38, 40-42, 44-55, 57-67, 69-79, 81-86, 88-93, 95-119, 121, 123
section
namespace OAI
namespace ContingencyTables.PaddedCompletions
open scoped BigOperators Classical
open RowColumnPenalties NestedPenaltyApplication BalancedBox
variable {I J : Type*} [Fintype I] [Fintype J]
noncomputable def smallRow (small : I → J → Bool) (X : I → J → ℕ) (i : I) : ℕ :=
  ∑ j, if small i j then X i j else 0
noncomputable def smallColumn (small : I → J → Bool) (B Y : I → J → ℕ) (j : J) : ℕ :=
  ∑ i, if small i j then B i j-Y i j else 0
noncomputable def rowLargeCount (small : I → J → Bool) (i : I) : ℕ :=
  ∑ j, if small i j then 0 else 1
noncomputable def columnLargeCount (small : I → J → Bool) (j : J) : ℕ :=
  ∑ i, if small i j then 0 else 1
def profile (small : I → J → Bool) (B X Y A : I → J → ℕ) : ((I × J) × Bool) → ℕ :=
  fun u => if u.2 then (if small u.1.1 u.1.2 then Y u.1.1 u.1.2 else B u.1.1 u.1.2-A u.1.1 u.1.2)
    else (if small u.1.1 u.1.2 then X u.1.1 u.1.2 else A u.1.1 u.1.2)
def Supported (small : I → J → Bool) (A : I → J → ℕ) : Prop :=
  ∀ i j, small i j=true → A i j=0
def OriginalResidualsNonnegative (small : I → J → Bool) (B X Y : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) : Prop :=
  (∀ i, smallRow small X i ≤ r i) ∧ (∀ j, smallColumn small B Y j ≤ c j)
omit [Fintype I] [Fintype J] in
lemma profile_inBox (small : I → J → Bool) (B X Y A : I → J → ℕ)
    (hX : ∀ i j, small i j=true → X i j ≤ B i j)
    (hY : ∀ i j, small i j=true → Y i j ≤ B i j)
    (hA : ∀ i j, small i j=false → A i j ≤ B i j) :
    InBox (fun u => B u.1.1 u.1.2) (profile small B X Y A) := by
  rintro ⟨⟨i,j⟩,t⟩
  cases t <;> cases hs : small i j <;> simp only [profile,hs,ite_true]
  · exact hA i j hs
  · exact hX i j hs
  · exact Nat.sub_le _ _
  · exact hY i j hs
omit [Fintype I] in
lemma profile_row (small : I → J → Bool) (B X Y A : I → J → ℕ)
    (hA : Supported small A) (i : I) :
    (∑ j, rowView (profile small B X Y A) i j)=smallRow small X i+∑ j, A i j := by
  unfold smallRow
  rw [← Finset.sum_add_distrib]
  apply Finset.sum_congr rfl
  intro j _
  cases hs : small i j
  · simp [rowView,profile,hs]
  · simp [rowView,profile,hs,hA i j hs]
omit [Fintype J] in
lemma profile_column (small : I → J → Bool) (B X Y A : I → J → ℕ)
    (hA : Supported small A) (hcap : ∀ i j, small i j=false → A i j ≤ B i j) (j : J) :
    (∑ i, columnView B (profile small B X Y A) i j)=smallColumn small B Y j+∑ i, A i j := by
  unfold smallColumn
  rw [← Finset.sum_add_distrib]
  apply Finset.sum_congr rfl
  intro i _
  cases hs : small i j
  · simpa [columnView,profile,hs] using Nat.sub_sub_self (hcap i j hs)
  · simp [columnView,profile,hs,hA i j hs]
omit [Fintype I] in
lemma profile_small_row (small : I → J → Bool) (B X Y A : I → J → ℕ) (i : I) :
    (∑ j, if small i j then rowView (profile small B X Y A) i j else 0)=smallRow small X i := by
  apply Finset.sum_congr rfl
  intro j _
  cases hs : small i j <;> simp [rowView,profile,hs]
omit [Fintype J] in
lemma profile_small_column (small : I → J → Bool) (B X Y A : I → J → ℕ) (j : J) :
    (∑ i, if small i j then columnView B (profile small B X Y A) i j else 0)=smallColumn small B Y j := by
  apply Finset.sum_congr rfl
  intro i _
  cases hs : small i j <;> simp [columnView,profile,hs]
/-- No positivity or balance assumption is imposed on the retained
small profile. Thus this exact identity covers transversals and defects. -/
theorem zero_penalty_iff_padded_completion (small : I → J → Bool) (B X Y A : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) (hA : Supported small A)
    (hX : ∀ i j, small i j=true → X i j ≤ B i j)
    (hY : ∀ i j, small i j=true → Y i j ≤ B i j)
    (hcap : ∀ i j, small i j=false → A i j ≤ B i j) :
    penalty RowColumnPenalties.cellLine (smallCoordinate small)
      (fullOffset B (fun i => r i+rowLargeCount small i*L) (fun j => c j+columnLargeCount small j*L))
      viewSlope (smallOffset small B r c) viewSlope (profile small B X Y A)=0 ↔
      OriginalResidualsNonnegative small B X Y r c ∧
        HasMargins A (fun i => r i-smallRow small X i+rowLargeCount small i*L)
          (fun j => c j-smallColumn small B Y j+columnLargeCount small j*L) := by
  rw [penalty_zero_iff small B r _ c _ _ (profile_inBox small B X Y A hX hY hcap)]
  simp only [FullConditions,profile_row small B X Y A hA,profile_column small B X Y A hA hcap,
    profile_small_row,profile_small_column,OriginalResidualsNonnegative,HasMargins]
  constructor
  · rintro ⟨hr,hc,hsr,hsc⟩
    refine ⟨⟨hsr,hsc⟩,?_,?_⟩
    · intro i; have h := hr i; have hs := hsr i; omega
    · intro j; have h := hc j; have hs := hsc j; omega
  · rintro ⟨⟨hsr,hsc⟩,hr,hc⟩
    refine ⟨?_,?_,hsr,hsc⟩
    · intro i; have h := hr i; have hs := hsr i; omega
    · intro j; have h := hc j; have hs := hsc j; omega
end ContingencyTables.PaddedCompletions
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PhysicalLargeProfiles.lean, lines 3, 7, 9-10, 12, 14-15, 17-21, 38, 55, 57
section
namespace OAI
namespace ContingencyTables.PhysicalLargeProfiles
open scoped BigOperators Classical
open LargePairEnumeration
variable {C : Type*}
@[reducible] def PhysicalAssignments (small : C → Bool) (M : C → ℕ) :=
  (l : LargeCell small) → Fin (M l.val+1)
noncomputable def physicalProfile (small : C → Bool) (M : C → ℕ)
    (z : SmallView small → ℕ) (a : PhysicalAssignments small M) (u : C×Bool) : ℕ :=
  if hs : small u.1=true then z (⟨u.1,hs⟩,u.2)
  else if u.2 then M u.1-(a ⟨u.1,Bool.eq_false_iff.mpr hs⟩).val
    else (a ⟨u.1,Bool.eq_false_iff.mpr hs⟩).val
variable [Fintype C]
end ContingencyTables.PhysicalLargeProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/CompletionCounts.lean, lines 3, 14, 16-17, 19, 21-22, 24-27, 29-30, 32-35, 37-38, 40-42, 44-46, 48-52, 54-56, 58-61, 63-69, 71-81, 83-96, 98-99, 101-111, 113-114, 116-120, 122-123, 125-127, 129-163, 165-192, 229, 231
section
namespace OAI
namespace ContingencyTables.CompletionCounts
open scoped BigOperators Classical
open RowColumnPenalties PaddedCompletions NestedPenaltyApplication
variable {I J : Type*} [Fintype I] [Fintype J]
def LargeCompletion (small : I → J → Bool) (R : I → ℕ) (C : J → ℕ) :=
  {A : Table R C // Supported small A.val}
noncomputable instance largeCompletionFintype (small : I → J → Bool) (R : I → ℕ) (C : J → ℕ) :
    Fintype (LargeCompletion small R C) := by
  unfold LargeCompletion
  infer_instance
def Assignment (small : I → J → Bool) (B : I → J → ℕ) :=
  {a : (i : I) → (j : J) → Fin (B i j+1) // ∀ i j, small i j=true → (a i j).val=0}
noncomputable instance assignmentFintype (small : I → J → Bool) (B : I → J → ℕ) :
    Fintype (Assignment small B) := by
  unfold Assignment
  infer_instance
def assignmentMatrix {small : I → J → Bool} {B : I → J → ℕ} (a : Assignment small B) : I → J → ℕ :=
  fun i j => (a.val i j).val
omit [Fintype I] [Fintype J] in
lemma assignment_supported {small : I → J → Bool} {B : I → J → ℕ} (a : Assignment small B) :
    Supported small (assignmentMatrix a) := a.property
omit [Fintype I] [Fintype J] in
lemma assignment_bounded {small : I → J → Bool} {B : I → J → ℕ} (a : Assignment small B) (i : I) (j : J) :
    assignmentMatrix a i j ≤ B i j := Nat.le_of_lt_succ (a.val i j).isLt
noncomputable def fullPenalty (small : I → J → Bool) (B X Y A : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) : ℝ :=
  penalty cellLine (smallCoordinate small)
    (fullOffset B (fun i => r i+rowLargeCount small i*L) (fun j => c j+columnLargeCount small j*L))
    viewSlope (smallOffset small B r c) viewSlope (profile small B X Y A)
def ZeroAssignments (small : I → J → Bool) (B X Y : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) :=
  {a : Assignment small B // fullPenalty small B X Y (assignmentMatrix a) r c L=0}
noncomputable instance zeroAssignmentsFintype (small : I → J → Bool) (B X Y : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) : Fintype (ZeroAssignments small B X Y r c L) := by
  unfold ZeroAssignments
  infer_instance
/-- The total padded residual mass is at most the original mass plus
one padding unit L for each large cell. -/
theorem padded_total_le (small : I → J → Bool) (X : I → J → ℕ) (r : I → ℕ) (L : ℕ) :
    (∑ i, (r i-smallRow small X i+rowLargeCount small i*L)) ≤
      (∑ i, r i)+(∑ i, rowLargeCount small i)*L := by
  rw [Finset.sum_add_distrib,Finset.sum_mul]
  exact Nat.add_le_add_right (Finset.sum_le_sum (fun i _ => Nat.sub_le _ _)) _
/-- This is the exact reason the paper's formal large capacity excludes
no padded completion. No large-range enumeration is used. -/
theorem capacity_excludes_none (small : I → J → Bool) (B X : I → J → ℕ)
    (r : I → ℕ) (L d C : ℕ) (hcount : (∑ i, rowLargeCount small i) ≤ d)
    (hC : (∑ i, r i)+d*L ≤ C) (hB : ∀ i j, small i j=false → B i j=C) :
    ∀ i j, small i j=false →
      (∑ k, (r k-smallRow small X k+rowLargeCount small k*L)) ≤ B i j := by
  intro i j hij
  rw [hB i j hij]
  exact (padded_total_le small X r L).trans
    ((Nat.add_le_add_left (Nat.mul_le_mul_right L hcount) _).trans hC)
theorem large_count_le_dimension (small : I → J → Bool) :
    (∑ i, rowLargeCount small i) ≤ Fintype.card I*Fintype.card J := by
  calc
    _ ≤ ∑ _ : I, Fintype.card J := by
      apply Finset.sum_le_sum
      intro i _
      unfold rowLargeCount
      calc
        _ ≤ ∑ _ : J, (1:ℕ) := by
          apply Finset.sum_le_sum
          intro j _
          split_ifs <;> omega
        _ = Fintype.card J := by simp
    _ = _ := by simp
noncomputable def paperCapacity (small : I → J → Bool) (r : I → ℕ) (d L U : ℕ) : I → J → ℕ :=
  fun i j => if small i j then U else (∑ k, r k)+d*L+U+2
/-- For the manuscript's exact C=N+dL+U+2, the capacity hypothesis of
the count equivalence follows just from the dimension allowance. -/
theorem paper_capacity_excludes_none (small : I → J → Bool) (X : I → J → ℕ)
    (r : I → ℕ) (d L U : ℕ) (hd : Fintype.card I*Fintype.card J ≤ d) :
    ∀ i j, small i j=false →
      (∑ k, (r k-smallRow small X k+rowLargeCount small k*L)) ≤ paperCapacity small r d L U i j := by
  apply capacity_excludes_none small (paperCapacity small r d L U) X r L d
    ((∑ k, r k)+d*L+U+2) ((large_count_le_dimension small).trans hd)
  · omega
  · intro i j hij
    simp [paperCapacity,hij]
def firstPaperSmall (r : I → ℕ) (c : J → ℕ) (U : ℕ) (i : I) (j : J) : Bool :=
  decide (r i<U ∨ c j<U)
omit [Fintype I] [Fintype J] in
/-- Thus the large set is exactly the complete large-margin rectangle. -/
lemma firstPaperSmall_false_iff (r : I → ℕ) (c : J → ℕ) (U : ℕ) (i : I) (j : J) :
    firstPaperSmall r c U i j=false ↔ U ≤ r i ∧ U ≤ c j := by
  simp [firstPaperSmall]
noncomputable def dimensionAllowance : ℕ :=
  10+(Fintype.card I+1)*(Fintype.card J+1)
lemma dimension_le_allowance : Fintype.card I*Fintype.card J ≤ dimensionAllowance (I := I) (J := J) := by
  unfold dimensionAllowance
  nlinarith
noncomputable def completionEquiv (small : I → J → Bool) (B X Y : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (hX : ∀ i j, small i j=true → X i j ≤ B i j)
    (hY : ∀ i j, small i j=true → Y i j ≤ B i j)
    (hres : OriginalResidualsNonnegative small B X Y r c)
    (hB : ∀ i j, small i j=false → (∑ k, (r k-smallRow small X k+rowLargeCount small k*L)) ≤ B i j) :
    ZeroAssignments small B X Y r c L ≃
      LargeCompletion small (fun i => r i-smallRow small X i+rowLargeCount small i*L)
        (fun j => c j-smallColumn small B Y j+columnLargeCount small j*L) where
  toFun a := ⟨⟨assignmentMatrix a.val,
    ((zero_penalty_iff_padded_completion small B X Y (assignmentMatrix a.val) r c L
      (assignment_supported a.val) hX hY (fun i j _ => assignment_bounded a.val i j)).mp a.property).2⟩,
    assignment_supported a.val⟩
  invFun A := by
    have hcap : ∀ i j, A.val.val i j ≤ B i j := by
      intro i j
      cases hs : small i j
      · exact (entry_le_total A.val.property i j).trans (hB i j hs)
      · rw [A.property i j hs]
        exact Nat.zero_le _
    let a : Assignment small B := ⟨fun i j => ⟨A.val.val i j,Nat.lt_succ_of_le (hcap i j)⟩,
      A.property⟩
    refine ⟨a,?_⟩
    exact (zero_penalty_iff_padded_completion small B X Y A.val.val r c L A.property hX hY
      (fun i j _ => hcap i j)).mpr ⟨hres,A.val.property⟩
  left_inv a := by
    apply Subtype.ext
    apply Subtype.ext
    funext i j
    apply Fin.ext
    rfl
  right_inv A := by
    apply Subtype.ext
    apply Subtype.ext
    rfl
/-- The finite hard marginal is exactly the padded completion count;
if an original residual is negative every zero-penalty term vanishes. -/
theorem hard_count_eq (small : I → J → Bool) (B X Y : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (hX : ∀ i j, small i j=true → X i j ≤ B i j)
    (hY : ∀ i j, small i j=true → Y i j ≤ B i j)
    (hB : ∀ i j, small i j=false → (∑ k, (r k-smallRow small X k+rowLargeCount small k*L)) ≤ B i j) :
    (∑ a : Assignment small B, if fullPenalty small B X Y (assignmentMatrix a) r c L=0 then (1:ℝ) else 0) =
      if OriginalResidualsNonnegative small B X Y r c then
        (Fintype.card (LargeCompletion small (fun i => r i-smallRow small X i+rowLargeCount small i*L)
          (fun j => c j-smallColumn small B Y j+columnLargeCount small j*L)):ℝ) else 0 := by
  by_cases hres : OriginalResidualsNonnegative small B X Y r c
  · rw [ite_eq_left hres]
    calc
      _ = (Fintype.card (ZeroAssignments small B X Y r c L):ℝ) := by
        rw [Finset.sum_boole,← Fintype.card_subtype]
        exact congrArg (fun n : ℕ => (n:ℝ)) (Fintype.card_congr
          (α := {a : Assignment small B // fullPenalty small B X Y (assignmentMatrix a) r c L=0})
          (β := ZeroAssignments small B X Y r c L) (Equiv.refl _))
      _ = _ := congrArg (fun n : ℕ => (n:ℝ))
        (Fintype.card_congr (completionEquiv small B X Y r c L hX hY hres hB))
  · rw [ite_eq_right hres]
    apply Finset.sum_eq_zero
    intro a _
    apply ite_eq_right
    intro hz
    exact hres ((zero_penalty_iff_padded_completion small B X Y (assignmentMatrix a) r c L
      (assignment_supported a) hX hY (fun i j _ => assignment_bounded a i j)).mp hz).1
end ContingencyTables.CompletionCounts
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/FirstPaperProfiles.lean, lines 4, 8, 10-11, 13, 15-18, 20-39, 41-53, 55, 57-78, 80, 82
section
namespace OAI
namespace ContingencyTables.FirstPaperProfiles
open scoped BigOperators Classical
open LargePairEnumeration PhysicalLargeProfiles CompletionCounts
variable {I J : Type*}
noncomputable def smallView (small : I → J → Bool)
    (z : SmallView (fun a : I×J => small a.1 a.2) → ℕ)
    (v : Bool) (i : I) (j : J) : ℕ :=
  if hs : small i j=true then z (⟨(i,j),hs⟩,v) else 0
/-- A choice for each large cell extends uniquely by zero on small cells,
exactly as used by the manuscript's supported residual completion sum. -/
noncomputable def supportedAssignmentEquiv (small : I → J → Bool) (B : I → J → ℕ) :
    PhysicalAssignments (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2) ≃
      Assignment small B where
  toFun a := ⟨fun i j => if hs : small i j=true then 0
      else a ⟨(i,j),Bool.eq_false_iff.mpr hs⟩,
    by intro i j hs; simp only [hs,dite_eq_left,Fin.val_zero]⟩
  invFun a l := a.val l.val.1 l.val.2
  left_inv a := by
    funext l
    have hs : small l.val.1 l.val.2=false := l.property
    simp [hs]
  right_inv a := by
    apply Subtype.ext
    funext i j
    by_cases hs : small i j=true
    · apply Fin.ext
      simp [hs,a.property i j hs]
    · simp [hs]
lemma physicalProfile_supported (small : I → J → Bool) (B : I → J → ℕ)
    (z : SmallView (fun a : I×J => small a.1 a.2) → ℕ)
    (a : Assignment small B) :
    physicalProfile (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2) z
      ((supportedAssignmentEquiv small B).symm a)=
      PaddedCompletions.profile small B (smallView small z false) (smallView small z true)
        (assignmentMatrix a) := by
  funext u
  rcases u with ⟨⟨i,j⟩,v⟩
  by_cases hs : small i j=true
  · cases v <;> simp [physicalProfile,hs,PaddedCompletions.profile,smallView]
  · cases v <;> simp [physicalProfile,hs,PaddedCompletions.profile,
      supportedAssignmentEquiv,assignmentMatrix] <;> rfl
variable [Fintype I] [Fintype J]
/-- The finite product used in the signature proof counts exactly the
supported assignments used in the residual completion equivalence. -/
theorem physicalHardSum_eq_supported (small : I → J → Bool) (B : I → J → ℕ)
    (z : SmallView (fun a : I×J => small a.1 a.2) → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) :
    (∑ a : PhysicalAssignments (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2),
      NestedPenaltyApplication.hardWeight RowColumnPenalties.cellLine
        (RowColumnPenalties.smallCoordinate small)
        (RowColumnPenalties.fullOffset B
          (fun i => r i+PaddedCompletions.rowLargeCount small i*L)
          (fun j => c j+PaddedCompletions.columnLargeCount small j*L)) RowColumnPenalties.viewSlope
        (RowColumnPenalties.smallOffset small B r c) RowColumnPenalties.viewSlope
        (physicalProfile (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2) z a))=
      ∑ a : Assignment small B,
        if fullPenalty small B (smallView small z false) (smallView small z true)
          (assignmentMatrix a) r c L=0 then (1:ℝ) else 0 := by
  apply Fintype.sum_equiv (supportedAssignmentEquiv small B)
  intro a
  have he := physicalProfile_supported small B z ((supportedAssignmentEquiv small B) a)
  rw [Equiv.symm_apply_apply] at he
  rw [he]
  rfl
end ContingencyTables.FirstPaperProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/FirstPaperPhysicalMarginal.lean, lines 4, 13, 15-17, 19, 21-26, 35-40, 151-172, 243, 245
section
namespace OAI
namespace ContingencyTables.FirstPaperPhysicalMarginal
open scoped BigOperators Classical
open LargePairEnumeration PhysicalLargeProfiles FirstPaperProfiles CompletionCounts
open RowColumnPenalties PaddedCompletions NestedPenaltyApplication BalancedBox
variable {I J : Type*} [Fintype I] [Fintype J]
noncomputable def fullHardFamily (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) : (((I×J)×Bool) → ℕ) → ℝ :=
  hardWeight cellLine (smallCoordinate small)
    (fullOffset B (fun i => r i+rowLargeCount small i*L)
      (fun j => c j+columnLargeCount small j*L)) viewSlope
    (smallOffset small B r c) viewSlope
noncomputable def hardMarginal (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (z : SmallView (fun a : I×J => small a.1 a.2) → ℕ) : ℝ :=
  ∑ a : PhysicalAssignments (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2),
    fullHardFamily small B r c L
      (physicalProfile (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2) z a)
/-- The exact finite marginal agrees with the original supported padded
completion count, on its actual capacity box. -/
theorem hardMarginal_eq_completionCount (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (z : SmallView (fun a : I×J => small a.1 a.2) → ℕ)
    (hz : ∀ u, z u≤B u.1.val.1 u.1.val.2)
    (hB : ∀ i j, small i j=false →
      (∑ k, (r k-smallRow small (smallView small z false) k+rowLargeCount small k*L))≤B i j) :
    hardMarginal small B r c L z=
      if OriginalResidualsNonnegative small B (smallView small z false) (smallView small z true) r c
      then (Fintype.card (LargeCompletion small
        (fun i => r i-smallRow small (smallView small z false) i+rowLargeCount small i*L)
        (fun j => c j-smallColumn small B (smallView small z true) j+columnLargeCount small j*L)):ℝ)
      else 0 := by
  unfold hardMarginal fullHardFamily
  rw [physicalHardSum_eq_supported]
  apply hard_count_eq
  · intro i j hs
    simpa only [smallView,hs,dite_eq_left] using hz (⟨(i,j),hs⟩,false)
  · intro i j hs
    simpa only [smallView,hs,dite_eq_left] using hz (⟨(i,j),hs⟩,true)
  · exact hB
end ContingencyTables.FirstPaperPhysicalMarginal
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/Repair.lean, lines 3, 14, 16, 18, 20-23, 25-34, 36-41, 43-49, 51-54, 56-64, 66-68, 70-74, 76-100, 119, 121
section
namespace OAI
namespace ContingencyTables
open Finset
variable {I J : Type*} [Fintype I] [Fintype J] [DecidableEq I] [DecidableEq J]
/-- A single unit transfer, allowing source and receiver to coincide. -/
def transferInt (X : I → J → ℕ) (source receiver : I × J) (i : I) (j : J) : ℤ :=
  X i j - (if i = source.1 ∧ j = source.2 then 1 else 0) +
    (if i = receiver.1 ∧ j = receiver.2 then 1 else 0)
omit [Fintype I] [Fintype J] in
theorem transferInt_nonnegative (X : I → J → ℕ) (source receiver : I × J)
    (hsource : 0 < X source.1 source.2) (i : I) (j : J) :
    0 ≤ transferInt X source receiver i j := by
  by_cases h : i = source.1 ∧ j = source.2
  · obtain ⟨rfl, rfl⟩ := h
    simp only [transferInt, and_self, ite_true]
    split_ifs <;> omega
  · simp only [transferInt, h, ite_false, sub_zero]
    split_ifs <;> omega
omit [Fintype I] in
theorem transferInt_row (X : I → J → ℕ) (source receiver : I × J) (i : I) :
    ∑ j, transferInt X source receiver i j = (∑ j, (X i j : ℤ)) -
      (if i = source.1 then 1 else 0) + (if i = receiver.1 then 1 else 0) := by
  simp only [transferInt, sum_add_distrib, sum_sub_distrib, ite_and]
  simp
omit [Fintype J] in
theorem transferInt_column (X : I → J → ℕ) (source receiver : I × J) (j : J) :
    ∑ i, transferInt X source receiver i j = (∑ i, (X i j : ℤ)) -
      (if j = source.2 then 1 else 0) + (if j = receiver.2 then 1 else 0) := by
  have h (i : I) (p : I × J) : (i = p.1 ∧ j = p.2) ↔ (j = p.2 ∧ i = p.1) := and_comm
  simp only [transferInt, sum_add_distrib, sum_sub_distrib, h, ite_and]
  simp
/-- The defect equation `q=x-e_t+e_s` identifies the sign convention. -/
def IsDefect (x q : I → J → ℕ) (negative positive : I × J) : Prop :=
  negative ≠ positive ∧
    ∀ i j, (q i j : ℤ) = transferInt x positive negative i j
omit [Fintype I] [Fintype J] in
theorem IsDefect.positive_entry {x q : I → J → ℕ} {s t : I × J}
    (h : IsDefect x q s t) : 0 < x t.1 t.2 := by
  have hst : ¬(t.1 = s.1 ∧ t.2 = s.2) := by
    rintro ⟨h₁, h₂⟩
    exact h.1 (Prod.ext h₁.symm h₂.symm)
  have heq := h.2 t.1 t.2
  simp only [transferInt, and_self, ite_true, hst, ite_false, add_zero] at heq
  omega
/-- The crossing receiver `(i',j)` in the manuscript. -/
def repairMatrix (x : I → J → ℕ) (s t : I × J) : I → J → ℕ :=
  fun i j => (transferInt x t (t.1, s.2) i j).toNat
omit [Fintype I] [Fintype J] in
theorem repairMatrix_cast {x q : I → J → ℕ} {s t : I × J}
    (h : IsDefect x q s t) (i : I) (j : J) :
    (repairMatrix x s t i j : ℤ) = transferInt x t (t.1, s.2) i j :=
  Int.toNat_of_nonneg (transferInt_nonnegative x t (t.1, s.2) h.positive_entry i j)
/-- The repaired matrix has the old row totals and old column-view totals.
The crossing cell may be large, and either of its coordinates may coincide
with those of the original defect cells. -/
theorem repairMatrix_margins {x q : I → J → ℕ} {s t : I × J}
    (h : IsDefect x q s t) (r : I → ℕ) (c : J → ℕ)
    (hr : ∀ i, ∑ j, x i j = r i) (hc : ∀ j, ∑ i, q i j = c j) :
    HasMargins (repairMatrix x s t) r c := by
  constructor
  · intro i
    apply Int.natCast_inj.mp
    rw [Nat.cast_sum]
    simp_rw [repairMatrix_cast h]
    rw [transferInt_row]
    simp only [sub_add_cancel, ← Nat.cast_sum, hr]
  · intro j
    apply Int.natCast_inj.mp
    rw [Nat.cast_sum]
    simp_rw [repairMatrix_cast h]
    rw [transferInt_column]
    have hcol : (∑ i, (q i j : ℤ)) = ∑ i, transferInt x t s i j := by
      apply sum_congr rfl
      intro i _
      exact h.2 i j
    rw [transferInt_column, ← Nat.cast_sum, hc] at hcol
    exact hcol.symm
end ContingencyTables
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/RepairResiduals.lean, lines 4, 13, 15-16, 18, 20-21, 23-24, 26-27, 29-36, 38-45, 47-64, 66-99, 101-106, 108-113, 115-130, 132, 134
section
namespace OAI
namespace ContingencyTables
open scoped BigOperators Classical
open PaddedCompletions CompletionCounts
variable {I J : Type*} [Fintype I] [Fintype J] [DecidableEq I] [DecidableEq J]
noncomputable def largeRow (small : I → J → Bool) (X : I → J → ℕ) (i : I) : ℕ :=
  ∑ j, if small i j then 0 else X i j
noncomputable def smallColumnView (small : I → J → Bool) (Q : I → J → ℕ) (j : J) : ℕ :=
  ∑ i, if small i j then Q i j else 0
noncomputable def largeColumnView (small : I → J → Bool) (Q : I → J → ℕ) (j : J) : ℕ :=
  ∑ i, if small i j then 0 else Q i j
omit [Fintype I] [DecidableEq I] [DecidableEq J] in
lemma row_small_large (small : I → J → Bool) (X : I → J → ℕ) (i : I) :
    smallRow small X i+largeRow small X i=∑ j, X i j := by
  unfold smallRow largeRow
  rw [←Finset.sum_add_distrib]
  apply Finset.sum_congr rfl
  intro j _
  cases small i j <;> simp
omit [Fintype J] [DecidableEq I] [DecidableEq J] in
lemma column_small_large (small : I → J → Bool) (Q : I → J → ℕ) (j : J) :
    smallColumnView small Q j+largeColumnView small Q j=∑ i, Q i j := by
  unfold smallColumnView largeColumnView
  rw [←Finset.sum_add_distrib]
  apply Finset.sum_congr rfl
  intro i _
  cases small i j <;> simp
omit [Fintype I] [Fintype J] in
lemma repairMatrix_large {small : I → J → Bool} {x q : I → J → ℕ} {s t : I×J}
    (h : IsDefect x q s t) (hs : small s.1 s.2=true) (ht : small t.1 t.2=true)
    (i : I) (j : J) (hij : small i j=false) :
    q i j=x i j ∧ x i j ≤ repairMatrix x s t i j := by
  have hne (w : I×J) (hw : small w.1 w.2=true) : ¬(i=w.1 ∧ j=w.2) := by
    rintro ⟨rfl,rfl⟩
    rw [hw] at hij
    contradiction
  have hst := hne s hs
  have htt := hne t ht
  constructor
  · apply Int.natCast_inj.mp
    rw [h.2]
    simp only [transferInt,hst,htt,↓reduceIte,sub_zero,add_zero]
  · have he := repairMatrix_cast h i j
    simp only [transferInt,htt,↓reduceIte,sub_zero] at he
    split_ifs at he <;> omega
/-- This covers small and large receivers and the two possible receiver
coincidences without a special case in the residual calculation. -/
theorem repairMatrix_small_sums {small : I → J → Bool} {x q : I → J → ℕ} {s t : I×J}
    (h : IsDefect x q s t) (hs : small s.1 s.2=true) (ht : small t.1 t.2=true) :
    (∀ i, smallRow small (repairMatrix x s t) i ≤ smallRow small x i) ∧
      (∀ j, smallColumnView small (repairMatrix x s t) j ≤ smallColumnView small q j) := by
  have hm := repairMatrix_margins h (fun i => ∑ j, x i j) (fun j => ∑ i, q i j)
    (fun _ => rfl) (fun _ => rfl)
  constructor
  · intro i
    have hlarge : largeRow small x i ≤ largeRow small (repairMatrix x s t) i := by
      apply Finset.sum_le_sum
      intro j _
      cases hij : small i j
      · exact (repairMatrix_large h hs ht i j hij).2
      · exact le_rfl
    have h0 := row_small_large small x i
    have h1 := row_small_large small (repairMatrix x s t) i
    rw [hm.1] at h1
    dsimp only at h1
    omega
  · intro j
    have hlarge : largeColumnView small q j ≤ largeColumnView small (repairMatrix x s t) j := by
      apply Finset.sum_le_sum
      intro i _
      cases hij : small i j
      · obtain ⟨he,hge⟩ := repairMatrix_large h hs ht i j hij
        simpa [he] using hge
      · exact le_rfl
    have h0 := column_small_large small q j
    have h1 := column_small_large small (repairMatrix x s t) j
    rw [hm.2] at h1
    dsimp only at h1
    omega
omit [Fintype I] [DecidableEq I] [DecidableEq J] in
lemma entry_le_smallRow (small : I → J → Bool) (X : I → J → ℕ) (i : I) (j : J)
    (hij : small i j=true) : X i j ≤ smallRow small X i := by
  have h := Finset.single_le_sum (fun k _ => Nat.zero_le (if small i k then X i k else 0))
    (Finset.mem_univ j)
  simpa only [smallRow,smallColumnView,hij,↓reduceIte] using h
omit [Fintype J] [DecidableEq I] [DecidableEq J] in
lemma entry_le_smallColumn (small : I → J → Bool) (Q : I → J → ℕ) (i : I) (j : J)
    (hij : small i j=true) : Q i j ≤ smallColumnView small Q j := by
  have h := Finset.single_le_sum (fun k _ => Nat.zero_le (if small k j then Q k j else 0))
    (Finset.mem_univ i)
  simpa only [smallRow,smallColumnView,hij,↓reduceIte] using h
/-- Every repaired small cell respects the manuscript's actual U box,
because one of its original incident margins is strictly below U. -/
theorem repairMatrix_small_capacity {x q : I → J → ℕ} {s t : I×J}
    (r : I → ℕ) (c : J → ℕ) (U : ℕ) (h : IsDefect x q s t)
    (hs : firstPaperSmall r c U s.1 s.2=true) (ht : firstPaperSmall r c U t.1 t.2=true)
    (hr : ∀ i, smallRow (firstPaperSmall r c U) x i ≤ r i)
    (hc : ∀ j, smallColumnView (firstPaperSmall r c U) q j ≤ c j)
    (i : I) (j : J) (hij : firstPaperSmall r c U i j=true) :
    repairMatrix x s t i j < U := by
  obtain ⟨hrow,hcol⟩ := repairMatrix_small_sums h hs ht
  have h1 := (entry_le_smallRow _ (repairMatrix x s t) i j hij).trans ((hrow i).trans (hr i))
  have h2 := (entry_le_smallColumn _ (repairMatrix x s t) i j hij).trans ((hcol j).trans (hc j))
  have hinc : r i<U ∨ c j<U := by simpa only [firstPaperSmall,decide_eq_true_eq] using hij
  rcases hinc with hinc|hinc
  · exact h1.trans_lt hinc
  · exact h2.trans_lt hinc
end ContingencyTables
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/RepairFibres.lean, lines 3, 12, 14-15, 17, 19-21, 23-40, 42-43, 51-54, 139, 141
section
namespace OAI
namespace ContingencyTables
open scoped BigOperators Classical
open PaddedCompletions
variable {I J : Type*} [Fintype I] [Fintype J] [DecidableEq I] [DecidableEq J]
def RowColumnPair (r : I → ℕ) (c : J → ℕ) :=
  {Z : (I → J → ℕ) × (I → J → ℕ) //
    (∀ i, ∑ j, Z.1 i j=r i) ∧ (∀ j, ∑ i, Z.2 i j=c j)}
instance rowColumnPairFinite (r : I → ℕ) (c : J → ℕ) : Finite (RowColumnPair r c) := by
  let encode : RowColumnPair r c → ((i : I) → J → Fin (r i+1)) × ((j : J) → I → Fin (c j+1)) :=
    fun Z => (fun i j => ⟨Z.val.1 i j,Nat.lt_succ_of_le (by
      rw [←Z.property.1 i]
      exact Finset.single_le_sum (f := fun k => Z.val.1 i k)
        (fun _ _ => Nat.zero_le _) (Finset.mem_univ j))⟩,
      fun j i => ⟨Z.val.2 i j,Nat.lt_succ_of_le (by
        rw [←Z.property.2 j]
        exact Finset.single_le_sum (f := fun k => Z.val.2 k j)
          (fun _ _ => Nat.zero_le _) (Finset.mem_univ i))⟩)
  apply Finite.of_injective encode
  intro X Y he
  apply Subtype.ext
  apply Prod.ext
  · funext i j
    exact congrArg Fin.val (congrFun (congrFun (congrArg Prod.fst he) i) j)
  · funext i j
    exact congrArg Fin.val (congrFun (congrFun (congrArg Prod.snd he) j) i)
noncomputable instance rowColumnPairFintype (r : I → ℕ) (c : J → ℕ) : Fintype (RowColumnPair r c) :=
  Fintype.ofFinite _
def ResidualTables (small : I → J → Bool) (r : I → ℕ) (c : J → ℕ)
    (rbar : I → ℕ) (cbar : J → ℕ) :=
  {T : Table rbar cbar // (∀ i, smallRow small T.val i ≤ r i) ∧
    (∀ j, smallColumnView small T.val j ≤ c j)}
end ContingencyTables
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PhysicalCompletionFibres.lean, lines 4, 13, 15-17, 19, 21-22, 24-34, 36-40, 42-55, 57-62, 64-84, 86-126, 128-137, 167, 169
section
namespace OAI
namespace ContingencyTables.PhysicalCompletionFibres
open scoped BigOperators Classical
open LargePairEnumeration PhysicalLargeProfiles RowColumnPenalties
open FirstPaperPhysicalMarginal PaddedCompletions NestedPenaltyApplication
variable {I J : Type*} [Fintype I] [Fintype J]
abbrev SmallProfile (small : I → J → Bool) :=
  SmallView (fun a : I×J => small a.1 a.2) → ℕ
/-- Full row/column views with one prescribed small profile. -/
def CompletionFibre (small : I → J → Bool) (B : I → J → ℕ)
    (r rbar : I → ℕ) (c cbar : J → ℕ) (z : SmallProfile small) :=
  {Z : RowColumnPair rbar cbar //
    (∀ i, smallRow small Z.val.1 i ≤ r i) ∧
    (∀ j, smallColumnView small Z.val.2 j ≤ c j) ∧
    (∀ i j (hs : small i j=true),
      Z.val.1 i j=z (⟨(i,j),hs⟩,false) ∧
      Z.val.2 i j=B i j-z (⟨(i,j),hs⟩,true)) ∧
    (∀ i j, small i j=false → Z.val.1 i j=Z.val.2 i j) ∧
    (∀ i j, small i j=false → Z.val.1 i j ≤ B i j)}
noncomputable instance completionFibreFintype (small : I → J → Bool) (B : I → J → ℕ)
    (r rbar : I → ℕ) (c cbar : J → ℕ) (z : SmallProfile small) :
    Fintype (CompletionFibre small B r rbar c cbar z) := by
  unfold CompletionFibre
  infer_instance
omit [Fintype I] [Fintype J] in
lemma physical_inBox (small : I → J → Bool) (B : I → J → ℕ)
    (z : SmallProfile small) (hz : ∀ u, z u ≤ B u.1.val.1 u.1.val.2)
    (a : PhysicalAssignments (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2)) :
    BalancedBox.InBox (fun u => B u.1.1 u.1.2)
      (physicalProfile (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2) z a) := by
  rintro ⟨⟨i,j⟩,b⟩
  by_cases hs : small i j=true
  · simpa only [physicalProfile,hs,dite_eq_left] using hz (⟨(i,j),hs⟩,b)
  · cases b
    · simpa only [physicalProfile,hs,dite_eq_right,Bool.false_eq_true,↓reduceIte,↓reduceDIte] using
        Nat.le_of_lt_succ (a ⟨(i,j),Bool.eq_false_iff.mpr hs⟩).isLt
    · simp only [physicalProfile,hs,↓reduceIte]
      exact Nat.sub_le _ _
noncomputable def fibreAssignment {small : I → J → Bool} {B : I → J → ℕ}
    {r rbar : I → ℕ} {c cbar : J → ℕ} {z : SmallProfile small}
    (Z : CompletionFibre small B r rbar c cbar z) :
    PhysicalAssignments (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2) :=
  fun a => ⟨Z.val.val.1 a.val.1 a.val.2,
    Nat.lt_succ_of_le (Z.property.2.2.2.2 _ _ a.property)⟩
lemma fibreAssignment_views {small : I → J → Bool} {B : I → J → ℕ}
    {r rbar : I → ℕ} {c cbar : J → ℕ} {z : SmallProfile small}
    (Z : CompletionFibre small B r rbar c cbar z) :
    let p := physicalProfile (fun a : I×J => small a.1 a.2)
      (fun a => B a.1 a.2) z (fibreAssignment Z)
    rowView p=Z.val.val.1 ∧ columnView B p=Z.val.val.2 := by
  dsimp only
  constructor
  · funext i j
    by_cases hs : small i j=true
    · simpa only [rowView,physicalProfile,hs,dite_eq_left] using
        (Z.property.2.2.1 i j hs).1.symm
    · simp only [rowView,physicalProfile,hs,Bool.false_eq_true,↓reduceIte,↓reduceDIte]
      rfl
  · funext i j
    by_cases hs : small i j=true
    · simpa only [columnView,physicalProfile,hs,dite_eq_left] using
        (Z.property.2.2.1 i j hs).2.symm
    · simp only [columnView,physicalProfile,hs,Bool.false_eq_true,↓reduceIte,↓reduceDIte,fibreAssignment]
      rw [Nat.sub_sub_self (Z.property.2.2.2.2 i j (Bool.eq_false_iff.mpr hs))]
      exact Z.property.2.2.2.1 i j (Bool.eq_false_iff.mpr hs)
noncomputable def zeroPhysicalEquiv (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) (z : SmallProfile small)
    (hz : ∀ u, z u ≤ B u.1.val.1 u.1.val.2) :
    {a : PhysicalAssignments (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2) //
      penalty cellLine (smallCoordinate small)
        (fullOffset B (fun i => r i+rowLargeCount small i*L)
          (fun j => c j+columnLargeCount small j*L)) viewSlope
        (smallOffset small B r c) viewSlope
        (physicalProfile (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2) z a)=0} ≃
      CompletionFibre small B (r) (fun i => r i+rowLargeCount small i*L)
        c (fun j => c j+columnLargeCount small j*L) z where
  toFun a := by
    let p := physicalProfile (fun a : I×J => small a.1 a.2) (fun a => B a.1 a.2) z a.val
    have hp := (penalty_zero_iff small B r _ c _ p (physical_inBox small B z hz a.val)).mp a.property
    refine ⟨⟨(rowView p,columnView B p),hp.1,hp.2.1⟩,hp.2.2.1,hp.2.2.2,?_,?_,?_⟩
    · intro i j hs
      simp [p,rowView,columnView,physicalProfile,hs]
    · intro i j hs
      have hcap := Nat.le_of_lt_succ (a.val ⟨(i,j),hs⟩).isLt
      simpa only [p,rowView,columnView,physicalProfile,hs,Bool.false_eq_true,dite_eq_right,
        ↓reduceIte,↓reduceDIte,Prod.fst,Prod.snd] using (Nat.sub_sub_self hcap).symm
    · intro i j hs
      simpa only [p,rowView,physicalProfile,hs,Bool.false_eq_true,dite_eq_right,
        ↓reduceIte,↓reduceDIte,Prod.fst] using Nat.le_of_lt_succ (a.val ⟨(i,j),hs⟩).isLt
  invFun Z := by
    refine ⟨fibreAssignment Z,?_⟩
    have hp := fibreAssignment_views Z
    apply (penalty_zero_iff small B r _ c _ _ (physical_inBox small B z hz _)).mpr
    unfold FullConditions
    rw [hp.1,hp.2]
    exact ⟨Z.val.property.1,Z.val.property.2,Z.property.1,Z.property.2.1⟩
  left_inv a := by
    apply Subtype.ext
    funext l
    apply Fin.ext
    simp only [fibreAssignment,rowView,physicalProfile,l.property,Bool.false_eq_true,
      ↓reduceIte,↓reduceDIte]
  right_inv Z := by
    apply Subtype.ext
    apply Subtype.ext
    exact Prod.ext (fibreAssignment_views Z).1 (fibreAssignment_views Z).2
/-- Exact equality, including all completion multiplicities. -/
theorem hardMarginal_eq_fibre_card (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) (z : SmallProfile small)
    (hz : ∀ u, z u ≤ B u.1.val.1 u.1.val.2) :
    hardMarginal small B r c L z=
      (Fintype.card (CompletionFibre small B r (fun i => r i+rowLargeCount small i*L)
        c (fun j => c j+columnLargeCount small j*L) z):ℝ) := by
  unfold hardMarginal fullHardFamily hardWeight
  rw [Finset.sum_boole,←Fintype.card_subtype]
  exact_mod_cast Fintype.card_congr (zeroPhysicalEquiv small B r c L z hz)
end ContingencyTables.PhysicalCompletionFibres
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/SmallContextFibres.lean, lines 3, 11, 13-15, 17, 19-20, 22-23, 25-30, 32-35, 37-39, 129-146, 163, 165
section
namespace OAI
namespace ContingencyTables.SmallContextFibres
open scoped BigOperators Classical
open PaddedCompletions CompletionCounts FirstPaperProfiles
open PhysicalCompletionFibres FirstPaperPhysicalMarginal LargePairEnumeration
variable {I J : Type*} [Fintype I] [Fintype J] [DecidableEq I] [DecidableEq J]
abbrev BoundedProfile (small : I → J → Bool) (B : I → J → ℕ) :=
  (u : SmallView (fun a : I×J => small a.1 a.2)) → Fin (B u.1.val.1 u.1.val.2+1)
def naturalProfile {small : I → J → Bool} {B : I → J → ℕ}
    (z : BoundedProfile small B) : SmallProfile small := fun u => (z u).val
omit [Fintype I] [Fintype J] [DecidableEq I] [DecidableEq J] in
lemma naturalProfile_injective (small : I → J → Bool) (B : I → J → ℕ) :
    Function.Injective (naturalProfile (small := small) (B := B)) := by
  intro x y he
  funext u
  exact Fin.ext (congrFun he u)
omit [Fintype I] [Fintype J] [DecidableEq I] [DecidableEq J] in
lemma naturalProfile_bounded {small : I → J → Bool} {B : I → J → ℕ}
    (z : BoundedProfile small B) (u) : naturalProfile z u ≤ B u.1.val.1 u.1.val.2 :=
  Nat.le_of_lt_succ (z u).isLt
noncomputable def smallQ (small : I → J → Bool) (B : I → J → ℕ)
    (z : SmallProfile small) (i : I) (j : J) : ℕ :=
  if hs : small i j=true then B i j-z (⟨(i,j),hs⟩,true) else 0
/-- The defect equation extends over the unchanged large completion. -/
lemma defect_fibre_views {small : I → J → Bool} {B : I → J → ℕ}
    {r rbar : I → ℕ} {c cbar : J → ℕ} {z : SmallProfile small} {s t : I×J}
    (Z : CompletionFibre small B r rbar c cbar z)
    (hs : small s.1 s.2=true) (ht : small t.1 t.2=true)
    (hd : IsDefect (smallView small z false) (smallQ small B z) s t) :
    IsDefect Z.val.val.1 Z.val.val.2 s t := by
  refine ⟨hd.1,?_⟩
  intro i j
  cases hij : small i j
  · have hns : ¬(i=s.1 ∧ j=s.2) := by rintro ⟨rfl,rfl⟩; rw [hs] at hij; contradiction
    have hnt : ¬(i=t.1 ∧ j=t.2) := by rintro ⟨rfl,rfl⟩; rw [ht] at hij; contradiction
    rw [←Z.property.2.2.2.1 i j hij]
    simp only [transferInt,hns,hnt,↓reduceIte,sub_zero,add_zero]
  · obtain ⟨hx,hq⟩ := Z.property.2.2.1 i j hij
    have he := hd.2 i j
    simp only [smallView,smallQ,hij,dite_eq_left,transferInt] at he
    simpa only [transferInt,hx,hq] using he
end ContingencyTables.SmallContextFibres
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/SmallContextCoordinates.lean, lines 4, 13, 15-16, 18, 20, 31, 131, 133
section
namespace OAI
namespace ContingencyTables.SmallContextCoordinates
open scoped Classical
open LargePairEnumeration
universe u
variable {I J : Type u} [LinearOrder I] [LinearOrder J]
abbrev Cells (small : I → J → Bool) := {a : I×J // small a.1 a.2=true}
end ContingencyTables.SmallContextCoordinates
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/SmallContextCount.lean, lines 3, 11, 13-15, 17-18, 168-192, 211, 213
section
namespace OAI
namespace ContingencyTables.SmallContextFibres
open scoped BigOperators Classical
open PaddedCompletions CompletionCounts FirstPaperProfiles
open PhysicalCompletionFibres FirstPaperPhysicalMarginal
variable {I J : Type*} [Fintype I] [Fintype J] [DecidableEq I] [DecidableEq J]
  [LinearOrder I] [LinearOrder J]
omit [DecidableEq I] [DecidableEq J] [LinearOrder I] [LinearOrder J] in
/-- The manuscript's actual capacity excludes no residual table. -/
theorem paper_residual_capacity (r : I → ℕ) (c : J → ℕ) (d L U : ℕ)
    (hd : Fintype.card I*Fintype.card J ≤ d)
    (T : ResidualTables (firstPaperSmall r c U) r c
      (fun i => r i+rowLargeCount (firstPaperSmall r c U) i*L)
      (fun j => c j+columnLargeCount (firstPaperSmall r c U) j*L)) (i : I) (j : J) :
    T.val.val i j ≤ paperCapacity (firstPaperSmall r c U) r d L U i j := by
  let small := firstPaperSmall r c U
  change T.val.val i j ≤ paperCapacity small r d L U i j
  cases hs : small i j
  · have he := entry_le_total T.val.property i j
    have hcount := (large_count_le_dimension small).trans hd
    have heq : (∑ k, (r k+rowLargeCount small k*L))=
        (∑ k, r k)+(∑ k, rowLargeCount small k)*L := by
      rw [Finset.sum_add_distrib,Finset.sum_mul]
    rw [heq] at he
    have hb := Nat.mul_le_mul_right L hcount
    simp only [paperCapacity,hs,Bool.false_eq_true,↓reduceIte]
    omega
  · have hr := (entry_le_smallRow small T.val.val i j hs).trans (T.property.1 i)
    have hc := (entry_le_smallColumn small T.val.val i j hs).trans (T.property.2 j)
    have hinc : r i<U ∨ c j<U := by simpa only [small,firstPaperSmall,decide_eq_true_eq] using hs
    simp only [paperCapacity,hs,↓reduceIte]
    rcases hinc with hinc|hinc <;> omega
end ContingencyTables.SmallContextFibres
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/IntegerLeafEnergy.lean, lines 3, 7, 9-10, 12, 208-210, 259, 261
section
namespace OAI
namespace ContingencyTables.IntegerWeightedTransport
open scoped BigOperators Classical
open FactorialSignatures
universe u
def IntegerExchangeAdjacent {C : Type*} [DecidableEq C] (X Y : C → ℕ) : Prop :=
  ∃ (D : C → ℕ) (i j : C), i ≠ j ∧ 0 < D i ∧ 0 < D j ∧
    X=removeOne D i ∧ Y=removeOne D j
end ContingencyTables.IntegerWeightedTransport
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/SmallContextEnumeration.lean, lines 5, 13, 15-18, 20, 22, 60-67, 69-79, 230, 252, 254
section
namespace OAI
namespace ContingencyTables.SmallContextEnumeration
open scoped BigOperators Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres
open LargePairEnumeration IntegerWeightedTransport
open FirstPaperPhysicalMarginal FirstPaperProfiles
universe u
variable {I J : Type u} [LinearOrder I] [LinearOrder J]
noncomputable def choiceProfile (small : I → J → Bool) (B : I → J → ℕ) (U : ℕ)
    (hB : ∀ i j, small i j=true → B i j=U)
    (x : Cells small → Fin (U+1)) : BoundedProfile small B := fun a =>
  ⟨if a.2 then U-(x a.1).val else (x a.1).val,by
    rw [hB _ _ a.1.property]
    cases a.2
    · exact (x a.1).isLt
    · exact Nat.lt_succ_of_le (Nat.sub_le _ _)⟩
omit [LinearOrder I] [LinearOrder J] in
lemma choiceProfile_balanced (small : I → J → Bool) (B : I → J → ℕ) (U : ℕ)
    (hB : ∀ i j, small i j=true → B i j=U) (x : Cells small → Fin (U+1)) :
    ∀ i j, smallView small (naturalProfile (choiceProfile small B U hB x)) false i j=
      smallQ small B (naturalProfile (choiceProfile small B U hB x)) i j := by
  intro i j
  cases hij : small i j
  · simp only [smallView,smallQ,hij,Bool.false_eq_true,↓reduceDIte]
  · simp only [smallView,smallQ,hij,dite_eq_left,naturalProfile,choiceProfile,
      Bool.false_eq_true,↓reduceIte,hB i j hij]
    exact (Nat.sub_sub_self (Nat.le_of_lt_succ (x ⟨(i,j),hij⟩).isLt)).symm
variable [Fintype I] [Fintype J]
end ContingencyTables.SmallContextEnumeration
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/SmallGraphProfiles.lean, lines 4, 8, 10-13, 15, 17, 19-20, 22-24, 26-27, 29-30, 84, 86
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped BigOperators Classical
open SmallContextCoordinates SmallContextEnumeration SmallContextFibres
open PhysicalCompletionFibres LargePairEnumeration BalancedBox
open IntegerWeightedTransport FirstPaperProfiles FactorialSignatures
universe u
variable {I J : Type u} [LinearOrder I] [LinearOrder J]
def Balanced (small : I → J → Bool) (B : I → J → ℕ) (z : SmallProfile small) : Prop :=
  ∀ i j, smallView small z false i j=smallQ small B z i j
def SingleDefect (small : I → J → Bool) (B : I → J → ℕ) (z : SmallProfile small) : Prop :=
  ∃ s t : I×J, small s.1 s.2=true ∧ small t.1 t.2=true ∧
    IsDefect (smallView small z false) (smallQ small B z) s t
def Pattern (small : I → J → Bool) (B : I → J → ℕ) (z : SmallProfile small) : Prop :=
  Balanced small B z ∨ SingleDefect small B z
abbrev Profiles (small : I → J → Bool) (B : I → J → ℕ) :=
  {z : BoundedProfile small B // Pattern small B (naturalProfile z)}
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PhysicalGraphVertices.lean, lines 3, 7, 9-12, 14, 16, 18-19, 21-22, 52, 54
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped BigOperators Classical
open SmallContextCoordinates SmallContextEnumeration SmallContextFibres
open PhysicalCompletionFibres LargePairEnumeration BalancedBox
open IntegerWeightedTransport FirstPaperProfiles
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
noncomputable instance profilesFintype (small : I → J → Bool) (B : I → J → ℕ) :
    Fintype (Profiles small B) := by unfold Profiles; infer_instance
noncomputable def vertices (small : I → J → Bool) (B : I → J → ℕ) : Finset (SmallProfile small) :=
  Finset.univ.image (fun z : Profiles small B => naturalProfile z.val)
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PhysicalPrefixEnergies.lean, lines 4, 8, 10-12, 14, 16, 59-61, 123, 125
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped BigOperators Classical
open SmallContextCoordinates SmallContextEnumeration SmallContextFibres
open PhysicalCompletionFibres LargePairEnumeration IntegerWeightedTransport
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
noncomputable def physicalEdges (small : I → J → Bool) (B : I → J → ℕ) :
    Finset (SmallProfile small×SmallProfile small) :=
  ((vertices small B) ×ˢ (vertices small B)).filter (fun p => IntegerExchangeAdjacent p.1 p.2)
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/SmallProfileRepair.lean, lines 4, 8, 10-11, 13, 15, 17-20, 22-24, 45-74, 76, 78
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres FirstPaperProfiles
universe u
variable {I J : Type u} [LinearOrder I] [LinearOrder J]
noncomputable def repairedProfile (small : I → J → Bool) (B : I → J → ℕ)
    (z : SmallProfile small) (s t : I×J) : SmallProfile small := fun a =>
  if a.2 then B a.1.val.1 a.1.val.2-repairMatrix (smallView small z false) s t a.1.val.1 a.1.val.2
  else repairMatrix (smallView small z false) s t a.1.val.1 a.1.val.2
lemma repairMatrix_pointwise (x y : I → J → ℕ) (s t : I×J) (i : I) (j : J)
    (h : x i j=y i j) : repairMatrix x s t i j=repairMatrix y s t i j := by
  simp only [repairMatrix,transferInt,h]
/-- Fixed ordered defect labels recover both old views from the literal
repaired profile; this does not forget the column-view complement. -/
theorem repairedProfile_injective (small : I → J → Bool) (B : I → J → ℕ)
    (s t : I×J) (z w : SmallProfile small)
    (hz : ∀ a,z a ≤ B a.1.val.1 a.1.val.2) (hw : ∀ a,w a ≤ B a.1.val.1 a.1.val.2)
    (hdz : IsDefect (smallView small z false) (smallQ small B z) s t)
    (hdw : IsDefect (smallView small w false) (smallQ small B w) s t)
    (he : repairedProfile small B z s t=repairedProfile small B w s t) : z=w := by
  have hx (a : Cells small) : z (a,false)=w (a,false) := by
    have heta : (⟨(a.val.1,a.val.2),a.property⟩ : Cells small)=a := Subtype.ext (Prod.eta a.val)
    have hh := congrArg (fun p : SmallProfile small => (p (a,false):ℤ)) he
    change (repairMatrix (smallView small z false) s t a.val.1 a.val.2:ℤ)=
      (repairMatrix (smallView small w false) s t a.val.1 a.val.2:ℤ) at hh
    rw [repairMatrix_cast hdz,repairMatrix_cast hdw] at hh
    simp only [transferInt,smallView,a.property,dite_eq_left] at hh
    simp only [heta] at hh
    omega
  funext a
  rcases a with ⟨a,b⟩
  cases b
  · exact hx a
  · have hdz' := hdz.2 a.val.1 a.val.2
    have hdw' := hdw.2 a.val.1 a.val.2
    have heta : (⟨(a.val.1,a.val.2),a.property⟩ : Cells small)=a := Subtype.ext (Prod.eta a.val)
    simp only [smallQ,smallView,a.property,dite_eq_left,transferInt] at hdz' hdw'
    simp only [heta,hx a] at hdz' hdw'
    have hzb := hz (a,true)
    have hwb := hw (a,true)
    dsimp only at hzb hwb
    omega
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/SmallRepairCapacity.lean, lines 4, 8, 10-12, 14, 16, 18-48, 50, 52
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres FirstPaperProfiles
open FirstPaperPhysicalMarginal PaddedCompletions CompletionCounts
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
/-- Positive hard marginal supplies an actual full completion. Its
preserved residual bounds force each repaired small entry below U. -/
theorem repair_small_capacity (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (z : SmallProfile (firstPaperSmall r c U))
    (hz : ∀ a,z a ≤ B a.1.val.1 a.1.val.2) (s t : I×J)
    (hs : firstPaperSmall r c U s.1 s.2=true) (ht : firstPaperSmall r c U t.1 t.2=true)
    (hd : IsDefect (smallView (firstPaperSmall r c U) z false)
      (smallQ (firstPaperSmall r c U) B z) s t)
    (hf : 0 < hardMarginal (firstPaperSmall r c U) B r c L z) :
    ∀ a : Cells (firstPaperSmall r c U),
      repairMatrix (smallView (firstPaperSmall r c U) z false) s t a.val.1 a.val.2 ≤ B a.val.1 a.val.2 := by
  have hcard : 0 < Fintype.card (CompletionFibre (firstPaperSmall r c U) B r
      (fun i => r i+rowLargeCount (firstPaperSmall r c U) i*L) c
      (fun j => c j+columnLargeCount (firstPaperSmall r c U) j*L) z) := by
    have h := hf
    rw [hardMarginal_eq_fibre_card _ _ _ _ _ z hz] at h
    exact_mod_cast h
  obtain ⟨Z⟩ := Fintype.card_pos_iff.mp hcard
  have hfull := defect_fibre_views Z hs ht hd
  intro a
  have hcap := repairMatrix_small_capacity r c U hfull hs ht Z.property.1 Z.property.2.1
    a.val.1 a.val.2 a.property
  have he : repairMatrix Z.val.val.1 s t a.val.1 a.val.2=
      repairMatrix (smallView (firstPaperSmall r c U) z false) s t a.val.1 a.val.2 := by
    apply repairMatrix_pointwise
    have hx := (Z.property.2.2.1 a.val.1 a.val.2 a.property).1
    simpa only [smallView,a.property,dite_eq_left] using hx
  rw [he] at hcap
  rw [hB _ _ a.property]
  exact Nat.le_of_lt hcap
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/ChoiceContextEnumeration.lean, lines 5, 9, 11-16, 18, 20, 22-23, 100, 102
section
namespace OAI
namespace ContingencyTables.SmallContextEnumeration
open scoped BigOperators Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres
open LargePairEnumeration
open FirstPaperPhysicalMarginal SmallGraphProfiles
open IntegerWeightedTransport
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
def rawChoice (small : I → J → Bool) (U : ℕ) (x : Cells small → Fin (U+1)) :
    SmallProfile small := fun p => if p.2 then U-(x p.1).val else (x p.1).val
end ContingencyTables.SmallContextEnumeration
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/RowMajorEnumeration.lean, lines 5, 9, 11-12, 14, 16, 18-19, 21-25, 27-29, 92, 94
section
namespace OAI
namespace ContingencyTables.RowMajorEnumeration
open scoped Classical
open SmallContextCoordinates
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
abbrev LexCells (small : I → J → Bool) :=
  {a : I×ₗJ // small (ofLex a).1 (ofLex a).2=true}
noncomputable def lexCellEquiv (small : I → J → Bool) : LexCells small ≃ Cells small where
  toFun a := ⟨ofLex a.val,a.property⟩
  invFun a := ⟨toLex a.val,a.property⟩
  left_inv _ := rfl
  right_inv _ := rfl
noncomputable def enumeration (small : I → J → Bool) : Fin (Fintype.card (Cells small)) ≃ Cells small :=
  (monoEquivOfFin (LexCells small) (Fintype.card_congr (lexCellEquiv small))).toEquiv.trans
    (lexCellEquiv small)
end ContingencyTables.RowMajorEnumeration
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/RowMajorPrefixFibres.lean, lines 5, 9, 11-14, 16, 18, 20-25, 96, 98
section
namespace OAI
namespace ContingencyTables.RowMajorEnumeration
open scoped BigOperators Classical
open SmallContextCoordinates SmallContextEnumeration SmallContextFibres
open PhysicalCompletionFibres LargePairEnumeration
open SmallGraphProfiles IntegerWeightedTransport
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
noncomputable def wordChoices (small : I → J → Bool) (U : ℕ) :
    (Fin (Fintype.card (Cells small)) → Fin (U+1)) ≃ (Cells small → Fin (U+1)) where
  toFun a := a ∘ (enumeration small).symm
  invFun a := a ∘ enumeration small
  left_inv a := by funext i; exact congrArg a ((enumeration small).symm_apply_apply i)
  right_inv a := by funext i; exact congrArg a ((enumeration small).apply_symm_apply i)
end ContingencyTables.RowMajorEnumeration
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/SmallRepairWords.lean, lines 4, 8, 10-13, 15, 17, 19-21, 23-26, 28-33, 35-37, 39-43, 45-55, 57-77, 93-109, 111, 113
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres FirstPaperProfiles
open FirstPaperPhysicalMarginal PaddedCompletions CompletionCounts
open SmallContextEnumeration RowMajorEnumeration
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
def PositiveDefects (small : I → J → Bool) (B : I → J → ℕ) (r : I → ℕ) (c : J → ℕ) (L : ℕ) :=
  {z : BoundedProfile small B // SingleDefect small B (naturalProfile z) ∧
    0 < hardMarginal small B r c L (naturalProfile z)}
noncomputable instance positiveDefectsFintype (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) : Fintype (PositiveDefects small B r c L) := by
  unfold PositiveDefects
  infer_instance
lemma defect_labels_exist (small : I → J → Bool) (B : I → J → ℕ) (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (z : PositiveDefects small B r c L) :
    ∃ st : Cells small×Cells small,IsDefect (smallView small (naturalProfile z.val) false)
      (smallQ small B (naturalProfile z.val)) st.1.val st.2.val := by
  obtain ⟨s,t,hs,ht,hd⟩ := z.property.1
  exact ⟨(⟨s,hs⟩,⟨t,ht⟩),hd⟩
noncomputable def defectLabels (small : I → J → Bool) (B : I → J → ℕ) (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (z : PositiveDefects small B r c L) : Cells small×Cells small :=
  Classical.choose (defect_labels_exist small B r c L z)
lemma defectLabels_spec (small : I → J → Bool) (B : I → J → ℕ) (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (z : PositiveDefects small B r c L) :
    IsDefect (smallView small (naturalProfile z.val) false) (smallQ small B (naturalProfile z.val))
      (defectLabels small B r c L z).1.val (defectLabels small B r c L z).2.val :=
  Classical.choose_spec (defect_labels_exist small B r c L z)
noncomputable def repairWord (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (z : PositiveDefects (firstPaperSmall r c U) B r c L) :
    Fin (Fintype.card (Cells (firstPaperSmall r c U))) → Fin (U+1) := fun j =>
  let st := defectLabels _ B r c L z
  let a := enumeration (firstPaperSmall r c U) j
  ⟨repairMatrix (smallView (firstPaperSmall r c U) (naturalProfile z.val) false)
      st.1.val st.2.val a.val.1 a.val.2,Nat.lt_succ_of_le (by
    exact (repair_small_capacity r c U L B hB (naturalProfile z.val)
      (naturalProfile_bounded z.val) st.1.val st.2.val st.1.property st.2.property
      (defectLabels_spec _ B r c L z) z.property.2 a).trans_eq (hB _ _ a.property))⟩
lemma repairWord_profile (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (z : PositiveDefects (firstPaperSmall r c U) B r c L) :
    rawChoice (firstPaperSmall r c U) U
      (wordChoices (firstPaperSmall r c U) U (repairWord r c U L B hB z))=
      repairedProfile (firstPaperSmall r c U) B (naturalProfile z.val)
        (defectLabels _ B r c L z).1.val (defectLabels _ B r c L z).2.val := by
  funext p
  rcases p with ⟨a,b⟩
  have he : (wordChoices (firstPaperSmall r c U) U (repairWord r c U L B hB z) a).val=
      repairMatrix (smallView (firstPaperSmall r c U) (naturalProfile z.val) false)
        (defectLabels _ B r c L z).1.val (defectLabels _ B r c L z).2.val a.val.1 a.val.2 := by
    change repairMatrix (smallView (firstPaperSmall r c U) (naturalProfile z.val) false)
      (defectLabels _ B r c L z).1.val (defectLabels _ B r c L z).2.val
      (enumeration (firstPaperSmall r c U) ((enumeration (firstPaperSmall r c U)).symm a)).val.1
      (enumeration (firstPaperSmall r c U) ((enumeration (firstPaperSmall r c U)).symm a)).val.2=_
    rw [Equiv.apply_symm_apply]
  cases b
  · exact he
  · change U-_ = B a.val.1 a.val.2-_
    rw [he,hB _ _ a.property]
theorem repairWord_type_injective (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U) :
    Function.Injective (fun z : PositiveDefects (firstPaperSmall r c U) B r c L =>
      (defectLabels _ B r c L z,repairWord r c U L B hB z)) := by
  intro x y he
  have hl := congrArg Prod.fst he
  dsimp only at hl
  have hr := congrArg (fun a => rawChoice (firstPaperSmall r c U) U
    (wordChoices (firstPaperSmall r c U) U a)) (congrArg Prod.snd he)
  rw [repairWord_profile,repairWord_profile,hl] at hr
  have hdx := defectLabels_spec (firstPaperSmall r c U) B r c L x
  rw [hl] at hdx
  apply Subtype.ext
  apply naturalProfile_injective (firstPaperSmall r c U) B
  exact repairedProfile_injective (firstPaperSmall r c U) B _ _ _ _
    (naturalProfile_bounded x.val) (naturalProfile_bounded y.val) hdx
    (defectLabels_spec _ B r c L y) hr
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/RawSmallChoiceProperties.lean, lines 3, 7, 9-10, 12, 14, 25-28, 30, 32
section
namespace OAI
namespace ContingencyTables.SmallContextEnumeration
open scoped Classical
open SmallContextCoordinates SmallContextFibres SmallGraphProfiles
universe u
variable {I J : Type u}
lemma rawChoice_injective (small : I → J → Bool) (U : ℕ) : Function.Injective (rawChoice small U) := by
  intro x y he
  funext a
  exact Fin.ext (congrFun he (a,false))
end ContingencyTables.SmallContextEnumeration
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PhysicalRepairGraph.lean, lines 5, 9, 11-14, 16, 18, 20-28, 30-32, 94, 96
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped BigOperators Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres FirstPaperProfiles
open FirstPaperPhysicalMarginal PaddedCompletions CompletionCounts
open SmallContextEnumeration RowMajorEnumeration IntegerWeightedTransport
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
noncomputable def repairEdges (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U) :
    Finset (SmallProfile (firstPaperSmall r c U)×SmallProfile (firstPaperSmall r c U)) :=
  let target := fun z => rawChoice (firstPaperSmall r c U) U
    (wordChoices (firstPaperSmall r c U) U (repairWord r c U L B hB z))
  (Finset.univ.image (fun z : PositiveDefects (firstPaperSmall r c U) B r c L =>
    (naturalProfile z.val,target z))) ∪
  (Finset.univ.image (fun z : PositiveDefects (firstPaperSmall r c U) B r c L =>
    (target z,naturalProfile z.val)))
noncomputable def fullEdges (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U) :=
  physicalEdges (firstPaperSmall r c U) B ∪ repairEdges r c U L B hB
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/FirstPaperPhysicalVariance.lean, lines 4, 8, 10-12, 14, 16, 18-20, 22-25, 27-29, 31-37, 85, 87
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres FirstPaperProfiles
open FirstPaperPhysicalMarginal CompletionCounts SmallContextEnumeration
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
abbrev PhysicalStates (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) :=
  {z : Profiles small B // 0 < hardMarginal small B r c L (naturalProfile z.val)}
noncomputable instance physicalStatesFintype (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) : Fintype (PhysicalStates small B r c L) := by
  unfold PhysicalStates
  infer_instance
noncomputable def physicalProfile (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) (z : PhysicalStates small B r c L) : SmallProfile small :=
  naturalProfile z.val.val
lemma physicalProfile_injective (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) :
    Function.Injective (physicalProfile small B r c L) := by
  intro x y h
  apply Subtype.ext
  apply Subtype.ext
  exact naturalProfile_injective small B h
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/FiniteExchangeDegree.lean, lines 3, 7, 9-10, 12, 14-16, 18-31, 33-34, 36-39, 41-44, 46, 48
section
namespace OAI
namespace ContingencyTables.IntegerWeightedTransport
open scoped Classical
open FactorialSignatures
variable {C : Type*} [DecidableEq C]
/-- The ordered pair records the coordinate raised and the coordinate lowered. -/
def exchangeTarget (X : C → ℕ) (i j : C) : C → ℕ := fun a =>
  X a+(if a=i then 1 else 0)-(if a=j then 1 else 0)
lemma adjacent_eq_exchangeTarget {X Y : C → ℕ} (h : IntegerExchangeAdjacent X Y) :
    ∃ i j,i≠j ∧ Y=exchangeTarget X i j := by
  obtain ⟨D,i,j,hij,hi,hj,rfl,rfl⟩ := h
  refine ⟨i,j,hij,?_⟩
  funext a
  unfold exchangeTarget removeOne
  by_cases hai : a=i
  · subst a
    simp only [hij,ite_true,ite_false,Nat.sub_zero]
    omega
  · by_cases haj : a=j
    · subst a
      simp only [hai,ite_true,ite_false,Nat.sub_zero,Nat.add_zero]
    · simp only [hai,haj,ite_false,Nat.sub_zero,Nat.add_zero]
noncomputable def exchangeCandidates [Fintype C] (X : C → ℕ) : Finset (C → ℕ) :=
  Finset.univ.image (fun p : C×C => exchangeTarget X p.1 p.2)
lemma adjacent_mem_candidates [Fintype C] {X Y : C → ℕ} (h : IntegerExchangeAdjacent X Y) :
    Y ∈ exchangeCandidates X := by
  obtain ⟨i,j,_,rfl⟩ := adjacent_eq_exchangeTarget h
  exact Finset.mem_image.mpr ⟨(i,j),Finset.mem_univ _,rfl⟩
theorem exchangeCandidates_card_le [Fintype C] (X : C → ℕ) :
    (exchangeCandidates X).card ≤ (Fintype.card C)^2 := by
  unfold exchangeCandidates
  exact (Finset.card_image_le).trans_eq (by simp only [Finset.card_univ,Fintype.card_prod,pow_two])
end ContingencyTables.IntegerWeightedTransport
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/FiniteRepairDegree.lean, lines 3, 7, 9, 11, 13-22, 24-38, 40-42, 44-49, 51-56, 58-62, 64, 66
section
namespace OAI
namespace ContingencyTables.IntegerWeightedTransport
open scoped Classical
variable {X D T : Type*} [Fintype D] [Fintype T]
omit [Fintype T] in
/-- If the source encoding is injective there is at most one outgoing
repair at a fixed state. -/
theorem outgoing_repair_card_le (x y : D → X) (hx : Function.Injective x) (v : X) :
    ((Finset.univ.filter (fun d => x d=v)).image y).card ≤ 1 := by
  have hsmall : (Finset.univ.filter (fun d => x d=v)).card ≤ 1 := by
    apply Finset.card_le_one.mpr
    intro a ha b hb
    exact hx ((Finset.mem_filter.mp ha).2.trans (Finset.mem_filter.mp hb).2.symm)
  exact Finset.card_image_le.trans hsmall
/-- The ordered defect type and repaired profile identify the source.
Consequently a fixed target has at most one inverse repair of each type. -/
theorem incoming_repair_card_le (x y : D → X) (label : D → T)
    (h : Function.Injective (fun d => (label d,y d))) (v : X) :
    ((Finset.univ.filter (fun d => y d=v)).image x).card ≤ Fintype.card T := by
  let S := {d : D // y d=v}
  have hlabel : Function.Injective (fun d : S => label d.val) := by
    intro a b he
    apply Subtype.ext
    exact h (Prod.ext he (a.property.trans b.property.symm))
  have hcard : Fintype.card S ≤ Fintype.card T := Fintype.card_le_of_injective _ hlabel
  have he : (Finset.univ.filter (fun d => y d=v)).card=Fintype.card S := by
    symm
    exact Fintype.card_subtype _
  exact Finset.card_image_le.trans (he.le.trans hcard)
noncomputable def repairNeighbors (x y : D → X) (v : X) : Finset X :=
  ((Finset.univ.filter (fun d => x d=v)).image y) ∪
    ((Finset.univ.filter (fun d => y d=v)).image x)
omit [Fintype T] in
lemma mem_repairNeighbors_forward (x y : D → X) (v : X) (d : D) (h : x d=v) :
    y d ∈ repairNeighbors x y v := by
  unfold repairNeighbors
  exact Finset.mem_union_left _
    (Finset.mem_image.mpr ⟨d,Finset.mem_filter.mpr ⟨Finset.mem_univ _,h⟩,rfl⟩)
omit [Fintype T] in
lemma mem_repairNeighbors_reverse (x y : D → X) (v : X) (d : D) (h : y d=v) :
    x d ∈ repairNeighbors x y v := by
  unfold repairNeighbors
  exact Finset.mem_union_right _
    (Finset.mem_image.mpr ⟨d,Finset.mem_filter.mpr ⟨Finset.mem_univ _,h⟩,rfl⟩)
theorem repairNeighbors_card_le (x y : D → X) (hx : Function.Injective x) (label : D → T)
    (h : Function.Injective (fun d => (label d,y d))) (v : X) :
    (repairNeighbors x y v).card ≤ 1+Fintype.card T := by
  exact (Finset.card_union_le _ _).trans
    (Nat.add_le_add (outgoing_repair_card_le x y hx v) (incoming_repair_card_le x y label h v))
end ContingencyTables.IntegerWeightedTransport
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PhysicalGraphDegree.lean, lines 5, 9, 11-13, 15, 17, 19-22, 24-47, 49-83, 85, 87
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres FirstPaperProfiles
open CompletionCounts SmallContextEnumeration RowMajorEnumeration IntegerWeightedTransport
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
noncomputable def fullNeighbors (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (v : SmallProfile (firstPaperSmall r c U)) :=
  ((fullEdges r c U L B hB).filter (fun p => p.1=v)).image Prod.snd
lemma fullNeighbors_subset (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (v : SmallProfile (firstPaperSmall r c U)) :
    fullNeighbors r c U L B hB v ⊆ exchangeCandidates v ∪
      repairNeighbors
        (fun z : PositiveDefects (firstPaperSmall r c U) B r c L => naturalProfile z.val)
        (fun z => rawChoice (firstPaperSmall r c U) U
          (wordChoices (firstPaperSmall r c U) U (repairWord r c U L B hB z))) v := by
  intro y hy
  obtain ⟨p,hp,rfl⟩ := Finset.mem_image.mp hy
  obtain ⟨he,hv⟩ := Finset.mem_filter.mp hp
  rcases Finset.mem_union.mp he with he|he
  · apply Finset.mem_union_left
    have ha := (Finset.mem_filter.mp he).2
    rw [hv] at ha
    exact adjacent_mem_candidates ha
  · apply Finset.mem_union_right
    rcases Finset.mem_union.mp he with he|he
    · obtain ⟨z,_,hz⟩ := Finset.mem_image.mp he
      subst p
      exact mem_repairNeighbors_forward _ _ v z hv
    · obtain ⟨z,_,hz⟩ := Finset.mem_image.mp he
      subst p
      exact mem_repairNeighbors_reverse _ _ v z hv
/-- Counting distinct neighbors, with repeated exchange/repair edges
removed by the finite-set union, gives exactly the source bound. -/
theorem fullNeighbors_card_le (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (v : SmallProfile (firstPaperSmall r c U)) :
    (fullNeighbors r c U L B hB v).card ≤ 5*(Fintype.card (Cells (firstPaperSmall r c U)))^2+1 := by
  let x := fun z : PositiveDefects (firstPaperSmall r c U) B r c L => naturalProfile z.val
  let y := fun z : PositiveDefects (firstPaperSmall r c U) B r c L =>
    rawChoice (firstPaperSmall r c U) U (wordChoices (firstPaperSmall r c U) U (repairWord r c U L B hB z))
  have hx : Function.Injective x := by
    intro a b he
    apply Subtype.ext
    exact naturalProfile_injective _ B he
  have hy : Function.Injective (fun z => (defectLabels _ B r c L z,y z)) := by
    intro a b he
    have hl := congrArg Prod.fst he
    have hr := congrArg Prod.snd he
    dsimp only at hl hr
    have hw : repairWord r c U L B hB a=repairWord r c U L B hB b :=
      (wordChoices (firstPaperSmall r c U) U).injective
        (rawChoice_injective (firstPaperSmall r c U) U hr)
    exact repairWord_type_injective r c U L B hB (Prod.ext hl hw)
  have hr := repairNeighbors_card_le x y hx (defectLabels _ B r c L) hy v
  have hc := exchangeCandidates_card_le v
  have hs := (Finset.card_le_card (fullNeighbors_subset r c U L B hB v)).trans (Finset.card_union_le _ _)
  change (fullNeighbors r c U L B hB v).card ≤ (exchangeCandidates v).card+(repairNeighbors x y v).card at hs
  have hcoord : Fintype.card (LargePairEnumeration.SmallView (fun a : I×J => firstPaperSmall r c U a.1 a.2))=
      2*Fintype.card (Cells (firstPaperSmall r c U)) := by
    change Fintype.card (Cells (firstPaperSmall r c U)×Bool)=_
    rw [Fintype.card_prod,Fintype.card_bool]
    omega
  rw [Fintype.card_prod] at hr
  change (repairNeighbors x y v).card ≤ _ at hr
  rw [hcoord] at hc
  nlinarith
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/RectangleCompletions.lean, lines 3, 7, 9, 11, 13-24, 118, 120
section
namespace OAI
namespace ContingencyTables.CompletionCounts
open scoped BigOperators Classical
variable {I J : Type*} [Fintype I] [Fintype J]
lemma sum_subtype_eq_of_zero {K : Type*} [Fintype K] (p : K → Prop)
    (f : K → ℕ) (hf : ∀ k,¬p k → f k=0) :
    (∑ k : {k // p k},f k.val)=∑ k,f k := by
  calc
    _ = ∑ k ∈ Finset.univ.filter p,f k := (Finset.sum_subtype _ (by simp) f).symm
    _ = ∑ k,f k := by
      rw [Finset.sum_filter]
      apply Finset.sum_congr rfl
      intro k _
      by_cases hk : p k
      · rw [ite_eq_left hk]
      · rw [ite_eq_right hk,hf k hk]
end ContingencyTables.CompletionCounts
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PhysicalResidualMargins.lean, lines 4, 8, 10-12, 14-15, 17-19, 21-23, 25-39, 41-51, 53-62, 64-79, 81-94, 116, 118
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped BigOperators Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres FirstPaperProfiles
open FirstPaperPhysicalMarginal CompletionCounts PaddedCompletions
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
noncomputable def residualRows (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) (z : PhysicalStates small B r c L) (i : I) : ℕ :=
  r i-smallRow small (smallView small (physicalProfile small B r c L z) false) i+rowLargeCount small i*L
noncomputable def residualColumns (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ) (z : PhysicalStates small B r c L) (j : J) : ℕ :=
  c j-smallColumn small B (smallView small (physicalProfile small B r c L z) true) j+columnLargeCount small j*L
lemma physical_weight_completions (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (z : PhysicalStates small B r c L)
    (hcap : ∀ i j,small i j=false → (∑ k,residualRows small B r c L z k) ≤ B i j) :
    hardMarginal small B r c L (physicalProfile small B r c L z)=
      (Fintype.card (LargeCompletion small (residualRows small B r c L z)
        (residualColumns small B r c L z)):ℝ) := by
  have h := hardMarginal_eq_completionCount small B r c L
    (physicalProfile small B r c L z) (naturalProfile_bounded z.val.val) hcap
  split_ifs at h with hres
  · exact h
  · have hp := z.property
    change 0 < hardMarginal small B r c L (physicalProfile small B r c L z) at hp
    rw [h] at hp
    exact False.elim (lt_irrefl _ hp)
lemma physical_completions_nonempty (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (z : PhysicalStates small B r c L)
    (hcap : ∀ i j,small i j=false → (∑ k,residualRows small B r c L z k) ≤ B i j) :
    Nonempty (LargeCompletion small (residualRows small B r c L z)
      (residualColumns small B r c L z)) := by
  apply Fintype.card_pos_iff.mp
  have hp := z.property
  change 0 < hardMarginal small B r c L (physicalProfile small B r c L z) at hp
  rw [physical_weight_completions small B r c L z hcap] at hp
  exact_mod_cast hp
lemma physical_residual_totals (small : I → J → Bool) (B : I → J → ℕ)
    (r : I → ℕ) (c : J → ℕ) (L : ℕ)
    (z : PhysicalStates small B r c L)
    (hcap : ∀ i j,small i j=false → (∑ k,residualRows small B r c L z k) ≤ B i j) :
    (∑ i,residualRows small B r c L z i)=∑ j,residualColumns small B r c L z j := by
  obtain ⟨A⟩ := physical_completions_nonempty small B r c L z hcap
  calc
    _ = ∑ i,∑ j,A.val.val i j := by simp_rw [A.val.property.1]
    _ = ∑ j,∑ i,A.val.val i j := Finset.sum_comm
    _ = _ := by simp_rw [A.val.property.2]
/-- Rows outside the large-margin rectangle have zero residual, as
forced by the actual positive completion count. -/
lemma physical_residual_row_zero (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (z : PhysicalStates (firstPaperSmall r c U) B r c L)
    (hcap : ∀ i j,firstPaperSmall r c U i j=false →
      (∑ k,residualRows (firstPaperSmall r c U) B r c L z k) ≤ B i j)
    (i : I) (hi : ¬U ≤ r i) :
    residualRows (firstPaperSmall r c U) B r c L z i=0 := by
  obtain ⟨A⟩ := physical_completions_nonempty _ B r c L z hcap
  rw [← A.val.property.1 i]
  apply Finset.sum_eq_zero
  intro j _
  apply A.property
  apply Bool.eq_true_of_ne_false
  intro hs
  exact hi ((firstPaperSmall_false_iff r c U i j).mp hs).1
lemma physical_residual_column_zero (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (z : PhysicalStates (firstPaperSmall r c U) B r c L)
    (hcap : ∀ i j,firstPaperSmall r c U i j=false →
      (∑ k,residualRows (firstPaperSmall r c U) B r c L z k) ≤ B i j)
    (j : J) (hj : ¬U ≤ c j) :
    residualColumns (firstPaperSmall r c U) B r c L z j=0 := by
  obtain ⟨A⟩ := physical_completions_nonempty _ B r c L z hcap
  rw [← A.val.property.2 j]
  apply Finset.sum_eq_zero
  intro i _
  apply A.property
  apply Bool.eq_true_of_ne_false
  intro hs
  exact hj ((firstPaperSmall_false_iff r c U i j).mp hs).2
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PhysicalPaperCapacity.lean, lines 3, 7, 9-10, 12-13, 15-23, 25, 27
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped BigOperators Classical
open PhysicalCompletionFibres FirstPaperProfiles FirstPaperPhysicalMarginal CompletionCounts
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
lemma physical_paper_capacity (small : I → J → Bool) (r : I → ℕ) (c : J → ℕ)
    (d L U : ℕ) (hd : Fintype.card I*Fintype.card J ≤ d)
    (z : PhysicalStates small (paperCapacity small r d L U) r c L) :
    ∀ i j,small i j=false →
      (∑ k,residualRows small (paperCapacity small r d L U) r c L z k) ≤
        paperCapacity small r d L U i j :=
  paper_capacity_excludes_none small
    (smallView small (physicalProfile small (paperCapacity small r d L U) r c L z) false)
    r d L U hd
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/PhysicalSmallGraph.lean, lines 4, 8, 10-12, 14-15, 17-36, 38-41, 43-47, 49-65, 67-77, 79, 81
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped BigOperators Classical
open SmallContextCoordinates SmallContextFibres PhysicalCompletionFibres FirstPaperProfiles
open CompletionCounts SmallContextEnumeration IntegerWeightedTransport
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
lemma fullEdges_symmetric (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (x y : SmallProfile (firstPaperSmall r c U)) :
    (x,y) ∈ fullEdges r c U L B hB ↔ (y,x) ∈ fullEdges r c U L B hB := by
  suffices hs : ∀ x y,(x,y) ∈ fullEdges r c U L B hB → (y,x) ∈ fullEdges r c U L B hB from
    ⟨hs x y,hs y x⟩
  intro x y he
  rcases Finset.mem_union.mp he with he|he
  · apply Finset.mem_union_left
    obtain ⟨hp,D,i,j,hij,hi,hj,hx,hy⟩ := Finset.mem_filter.mp he
    exact Finset.mem_filter.mpr ⟨Finset.mem_product.mpr (Finset.mem_product.mp hp).symm,
      D,j,i,hij.symm,hj,hi,hy,hx⟩
  · apply Finset.mem_union_right
    rcases Finset.mem_union.mp he with he|he
    · apply Finset.mem_union_right
      obtain ⟨z,hz,he⟩ := Finset.mem_image.mp he
      exact Finset.mem_image.mpr ⟨z,hz,Prod.ext (congrArg Prod.snd he) (congrArg Prod.fst he)⟩
    · apply Finset.mem_union_left
      obtain ⟨z,hz,he⟩ := Finset.mem_image.mp he
      exact Finset.mem_image.mpr ⟨z,hz,Prod.ext (congrArg Prod.snd he) (congrArg Prod.fst he)⟩
noncomputable def physicalAdjacent (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (x y : PhysicalStates (firstPaperSmall r c U) B r c L) : Prop :=
  (physicalProfile _ B r c L x,physicalProfile _ B r c L y) ∈ fullEdges r c U L B hB
lemma physicalAdjacent_symmetric (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (x y : PhysicalStates (firstPaperSmall r c U) B r c L) :
    physicalAdjacent r c U L B hB x y ↔ physicalAdjacent r c U L B hB y x :=
  fullEdges_symmetric r c U L B hB _ _
lemma physicalAdjacent_degree (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (x : PhysicalStates (firstPaperSmall r c U) B r c L) :
    (Finset.univ.filter (physicalAdjacent r c U L B hB x)).card ≤
      5*(Fintype.card (Cells (firstPaperSmall r c U)))^2+1 := by
  let p := physicalProfile (firstPaperSmall r c U) B r c L
  have hsub : (Finset.univ.filter (physicalAdjacent r c U L B hB x)).image p ⊆
      fullNeighbors r c U L B hB (p x) := by
    intro y hy
    obtain ⟨z,hz,rfl⟩ := Finset.mem_image.mp hy
    exact Finset.mem_image.mpr ⟨(p x,p z),Finset.mem_filter.mpr
      ⟨(Finset.mem_filter.mp hz).2,rfl⟩,rfl⟩
  calc
    _ = ((Finset.univ.filter (physicalAdjacent r c U L B hB x)).image p).card :=
      (Finset.card_image_of_injective _ (physicalProfile_injective _ B r c L)).symm
    _ ≤ (fullNeighbors r c U L B hB (p x)).card := Finset.card_le_card hsub
    _ ≤ _ := fullNeighbors_card_le r c U L B hB (p x)
lemma physicalAdjacent_degree_allowance (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (hB : ∀ i j,firstPaperSmall r c U i j=true → B i j=U)
    (x : PhysicalStates (firstPaperSmall r c U) B r c L) :
    (Finset.univ.filter (physicalAdjacent r c U L B hB x)).card ≤
      5*(dimensionAllowance (I := I) (J := J))^2+1 := by
  have hc : Fintype.card (Cells (firstPaperSmall r c U)) ≤ dimensionAllowance (I := I) (J := J) := by
    calc
      _ ≤ Fintype.card (I×J) := Fintype.card_subtype_le _
      _ = Fintype.card I*Fintype.card J := Fintype.card_prod _ _
      _ ≤ _ := dimension_le_allowance
  exact (physicalAdjacent_degree r c U L B hB x).trans (by gcongr)
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Sampling/SmallProposal.lean, lines 4, 8, 10, 12-27, 29-39, 56, 58
section
namespace OAI
namespace ContingencyTables
noncomputable def smallProposal (d : ℕ) : ℝ := 1/(2:ℝ)^(Nat.clog 2 (32*d^2))
lemma smallProposal_bounds (d : ℕ) (hd : 1 ≤ d) :
    0 < smallProposal d ∧ 1/(64*(d:ℝ)^2) ≤ smallProposal d ∧
      smallProposal d ≤ 1/(32*(d:ℝ)^2) := by
  have hd0 : (0:ℝ) < d := by exact_mod_cast (show 0 < d by omega)
  have hn : 1 < 32*d^2 := by nlinarith
  have hlo := Nat.le_pow_clog (by decide : 1 < 2) (32*d^2)
  have hp := Nat.pow_pred_clog_lt_self (by decide : 1 < 2) hn
  have he : 2^Nat.clog 2 (32*d^2) = 2^(Nat.clog 2 (32*d^2)).pred*2 := by
    conv_lhs => rw [← Nat.succ_pred_eq_of_pos (Nat.clog_pos (by decide : 1 < 2) hn)]
    exact pow_succ _ _
  have hhi : 2^Nat.clog 2 (32*d^2) ≤ 64*d^2 := by rw [he]; omega
  have hloR : 32*(d:ℝ)^2 ≤ (2:ℝ)^Nat.clog 2 (32*d^2) := by exact_mod_cast hlo
  have hhiR : (2:ℝ)^Nat.clog 2 (32*d^2) ≤ 64*(d:ℝ)^2 := by exact_mod_cast hhi
  refine ⟨by unfold smallProposal; positivity,?_,?_⟩
  · exact one_div_le_one_div_of_le (by positivity) hhiR
  · exact one_div_le_one_div_of_le (by positivity) hloR
lemma smallProposal_degree (d : ℕ) (hd : 1 ≤ d) :
    ((5*d^2+1:ℕ):ℝ)*smallProposal d ≤ 1/2 := by
  have hd0 : (0:ℝ) < d := by exact_mod_cast (show 0 < d by omega)
  have hsq : (1:ℝ) ≤ (d:ℝ)^2 := by exact_mod_cast (show 1 ≤ d^2 by nlinarith)
  have hm := mul_le_mul_of_nonneg_left (smallProposal_bounds d hd).2.2
    (show (0:ℝ) ≤ (5*d^2+1:ℕ) by positivity)
  apply hm.trans
  rw [mul_one_div]
  apply (div_le_iff₀ (show (0:ℝ) < 32*(d:ℝ)^2 by positivity)).mpr
  push_cast
  nlinarith
end ContingencyTables
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/MetropolisChain.lean, lines 3, 13, 15-16, 18, 20, 22, 24-25, 27-28, 30-32, 34-41, 43-59, 61-77, 79-89, 148, 150, 152
section
namespace OAI
namespace ContingencyTables.MetropolisChain
open CommonBasesFPRAS
open scoped BigOperators Classical
noncomputable section
variable {X : Type*} [Fintype X] [Nonempty X]
def normalizer (w : X → ℝ) : ℝ := ∑ x, w x
theorem normalizer_pos (w : X → ℝ) (hw : ∀ x, 0 < w x) : 0 < normalizer w := by
  exact Finset.sum_pos (fun x _ => hw x) Finset.univ_nonempty
def move (w : X → ℝ) (Adj : X → X → Prop) (β : ℝ) (x y : X) : ℝ :=
  if Adj x y then β * min 1 (w y / w x) else 0
theorem accept_mass (a b : ℝ) (ha : 0 < a) :
    a * min 1 (b / a) = min a b := by
  rw [mul_min_of_nonneg _ _ ha.le, mul_one, mul_div_cancel₀ _ (ne_of_gt ha)]
omit [Fintype X] [Nonempty X] in
theorem move_nonnegative (w : X → ℝ) (hw : ∀ x, 0 < w x)
    (Adj : X → X → Prop) (β : ℝ) (hβ : 0 ≤ β) (x y : X) :
    0 ≤ move w Adj β x y := by
  unfold move
  split_ifs
  · exact mul_nonneg hβ (le_min (by norm_num) (div_nonneg (hw y).le (hw x).le))
  · exact le_rfl
omit [Nonempty X] in
theorem move_reversible (w : X → ℝ) (hw : ∀ x, 0 < w x)
    (Adj : X → X → Prop) (hsym : ∀ x y, Adj x y ↔ Adj y x)
    (β : ℝ) (x y : X) :
    (w x / normalizer w) * move w Adj β x y =
      (w y / normalizer w) * move w Adj β y x := by
  unfold move
  by_cases h : Adj x y
  · rw [ite_eq_left h, ite_eq_left ((hsym x y).mp h)]
    have hx := accept_mass (w x) (w y) (hw x)
    have hy := accept_mass (w y) (w x) (hw y)
    calc
      _ = β * (w x * min 1 (w y / w x)) / normalizer w := by ring
      _ = β * min (w x) (w y) / normalizer w := by rw [hx]
      _ = β * (w y * min 1 (w x / w y)) / normalizer w := by rw [hy, min_comm]
      _ = _ := by ring
  · simp only [h, (hsym x y).not.mp h, ite_false, mul_zero]
omit [Nonempty X] in
theorem move_row_bound (w : X → ℝ) (Adj : X → X → Prop) (β : ℝ) (hβ : 0 ≤ β)
    (D : ℕ) (hdegree : ∀ x, (Finset.univ.filter (Adj x)).card ≤ D)
    (hproposal : (D : ℝ) * β ≤ 1 / 2) (x : X) : ∑ y, move w Adj β x y ≤ 1 / 2 := by
  calc
    _ ≤ ∑ y : X, if Adj x y then β else 0 := by
      apply Finset.sum_le_sum
      intro y _
      unfold move
      split_ifs
      · exact (mul_le_mul_of_nonneg_left (min_le_left _ _) hβ).trans_eq (mul_one β)
      · exact le_rfl
    _ = ((Finset.univ.filter (Adj x)).card : ℝ) * β := by
      rw [← Finset.sum_filter]
      simp
    _ ≤ (D : ℝ) * β := mul_le_mul_of_nonneg_right (by exact_mod_cast hdegree x) hβ
    _ ≤ 1 / 2 := hproposal
def chain (w : X → ℝ) (hw : ∀ x, 0 < w x)
    (Adj : X → X → Prop) (hsym : ∀ x y, Adj x y ↔ Adj y x)
    (β : ℝ) (hβ : 0 ≤ β) (D : ℕ)
    (hdegree : ∀ x, (Finset.univ.filter (Adj x)).card ≤ D)
    (hproposal : (D : ℝ) * β ≤ 1 / 2) : FiniteChain X :=
  FiniteChain.ofMoves (fun x => w x / normalizer w) (move w Adj β)
    (fun x => div_pos (hw x) (normalizer_pos w hw))
    (by rw [← Finset.sum_div]; exact div_self (ne_of_gt (normalizer_pos w hw)))
    (move_nonnegative w hw Adj β hβ)
    (move_row_bound w Adj β hβ D hdegree hproposal)
    (move_reversible w hw Adj hsym β)
end
end ContingencyTables.MetropolisChain
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/ReferenceCompletionBlock.lean, lines 5, 9, 11-12, 14-15, 17-18, 20-23, 25-28, 30-56, 74, 76
section
namespace OAI
namespace ContingencyTables.SmallGraphProfiles
open scoped BigOperators Classical
open PhysicalCompletionFibres FirstPaperPhysicalMarginal CompletionCounts
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
abbrev LargeRows (r : I → ℕ) (U : ℕ) := {i // U ≤ r i}
abbrev LargeColumns (c : J → ℕ) (U : ℕ) := {j // U ≤ c j}
noncomputable def referenceRows (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (i₀ : LargeRows r U) (z : PhysicalStates (firstPaperSmall r c U) B r c L)
    (i : Option {i : LargeRows r U // i ≠ i₀}) : ℕ :=
  residualRows (firstPaperSmall r c U) B r c L z ((Equiv.optionSubtypeNe i₀) i).val
noncomputable def referenceColumns (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (j₀ : LargeColumns c U) (z : PhysicalStates (firstPaperSmall r c U) B r c L)
    (j : Option {j : LargeColumns c U // j ≠ j₀}) : ℕ :=
  residualColumns (firstPaperSmall r c U) B r c L z ((Equiv.optionSubtypeNe j₀) j).val
lemma reference_totals (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (B : I → J → ℕ)
    (i₀ : LargeRows r U) (j₀ : LargeColumns c U)
    (z : PhysicalStates (firstPaperSmall r c U) B r c L)
    (hcap : ∀ i j,firstPaperSmall r c U i j=false →
      (∑ k,residualRows (firstPaperSmall r c U) B r c L z k) ≤ B i j) :
    (∑ i,referenceRows r c U L B i₀ z i)=∑ j,referenceColumns r c U L B j₀ z j := by
  unfold referenceRows referenceColumns
  rw [(Equiv.optionSubtypeNe i₀).sum_comp
    (fun i : LargeRows r U => residualRows (firstPaperSmall r c U) B r c L z i.val),
    (Equiv.optionSubtypeNe j₀).sum_comp
    (fun j : LargeColumns c U => residualColumns (firstPaperSmall r c U) B r c L z j.val)]
  have hr : (∑ i : LargeRows r U,residualRows (firstPaperSmall r c U) B r c L z i.val)=
      ∑ i,residualRows (firstPaperSmall r c U) B r c L z i := by
    convert sum_subtype_eq_of_zero (fun i => U ≤ r i)
      (residualRows (firstPaperSmall r c U) B r c L z)
      (physical_residual_row_zero r c U L B z hcap) using 1
    congr 2
    exact Subsingleton.elim _ _
  have hc : (∑ j : LargeColumns c U,residualColumns (firstPaperSmall r c U) B r c L z j.val)=
      ∑ j,residualColumns (firstPaperSmall r c U) B r c L z j := by
    convert sum_subtype_eq_of_zero (fun j => U ≤ c j)
      (residualColumns (firstPaperSmall r c U) B r c L z)
      (physical_residual_column_zero r c U L B z hcap) using 1
    congr 2
    exact Subsingleton.elim _ _
  rw [hr,hc]
  exact physical_residual_totals _ B r c L z hcap
end ContingencyTables.SmallGraphProfiles
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/SignedMarginTranslation.lean, lines 3, 7, 9, 11, 13-17, 19-22, 24-31, 33-37, 39-40, 42-44, 46-50, 52-58, 86, 88
section
namespace OAI
namespace ContingencyTables.CompletionTranslation
open scoped BigOperators
variable {I J : Type*} [Fintype I] [Fintype J]
def star (R : Option I → ℤ) (P : Option J → ℤ) : Option I → Option J → ℤ
  | some _,some _ => 0
  | some i,none => R (some i)
  | none,some j => P (some j)
  | none,none => R none-∑ j,P (some j)
omit [Fintype I] in
lemma star_rows (R : Option I → ℤ) (P : Option J → ℤ) (i : Option I) :
    (∑ j,star R P i j)=R i := by
  cases i <;> simp only [Fintype.sum_option,star,Finset.sum_const_zero] <;> ring
lemma star_columns (R : Option I → ℤ) (P : Option J → ℤ)
    (htotal : (∑ i,R i)=∑ j,P j) (j : Option J) : (∑ i,star R P i j)=P j := by
  cases j with
  | none =>
    simp only [Fintype.sum_option] at htotal
    simp only [Fintype.sum_option,star]
    omega
  | some j => simp only [Fintype.sum_option,star,Finset.sum_const_zero,add_zero]
omit [Fintype I] in
lemma star_neg (R : Option I → ℤ) (P : Option J → ℤ) :
    star (fun i => -R i) (fun j => -P j)=fun i j => -star R P i j := by
  funext i j
  cases i <;> cases j <;> simp only [star,Finset.sum_neg_distrib] <;> ring
def between (R₀ R₁ : Option I → ℕ) (P₀ P₁ : Option J → ℕ) : Option I → Option J → ℤ :=
  star (fun i => (R₁ i:ℤ)-R₀ i) (fun j => (P₁ j:ℤ)-P₀ j)
omit [Fintype I] in
lemma between_rows (R₀ R₁ : Option I → ℕ) (P₀ P₁ : Option J → ℕ) (i : Option I) :
    (∑ j,between R₀ R₁ P₀ P₁ i j)=(R₁ i:ℤ)-R₀ i := star_rows _ _ i
lemma between_columns (R₀ R₁ : Option I → ℕ) (P₀ P₁ : Option J → ℕ)
    (h₀ : (∑ i,R₀ i)=∑ j,P₀ j) (h₁ : (∑ i,R₁ i)=∑ j,P₁ j) (j : Option J) :
    (∑ i,between R₀ R₁ P₀ P₁ i j)=(P₁ j:ℤ)-P₀ j := by
  apply star_columns
  simp only [Finset.sum_sub_distrib,← Nat.cast_sum,h₀,h₁]
omit [Fintype I] in
lemma between_reverse (R₀ R₁ : Option I → ℕ) (P₀ P₁ : Option J → ℕ) :
    between R₁ R₀ P₁ P₀=fun i j => -between R₀ R₁ P₀ P₁ i j := by
  have hR : (fun i => (R₀ i:ℤ)-R₁ i)=fun i => -((R₁ i:ℤ)-R₀ i) := by funext i; ring
  have hP : (fun j => (P₀ j:ℤ)-P₁ j)=fun j => -((P₁ j:ℤ)-P₀ j) := by funext j; ring
  unfold between
  rw [hR,hP,star_neg]
end ContingencyTables.CompletionTranslation
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/TranslatedCompletions.lean, lines 3, 7, 9, 11, 13-14, 16-20, 22-37, 39-43, 45-50, 52-57, 59-67, 69-73, 75-83, 85-93, 95-116, 118-122, 124, 126
section
namespace OAI
namespace ContingencyTables.CompletionTranslation
open scoped BigOperators
variable {I J : Type*} [Fintype I] [Fintype J]
def Accepted (R : I → ℕ) (P : J → ℕ) (D : I → J → ℤ) :=
  {X : Table R P // ∀ i j,0 ≤ (X.val i j:ℤ)+D i j}
noncomputable instance acceptedFintype (R : I → ℕ) (P : J → ℕ) (D : I → J → ℤ) :
    Fintype (Accepted R P D) := by
  unfold Accepted
  classical
  infer_instance
def translate (R₀ R₁ : I → ℕ) (P₀ P₁ : J → ℕ) (D : I → J → ℤ)
    (hR : ∀ i,(∑ j,D i j)=(R₁ i:ℤ)-R₀ i)
    (hP : ∀ j,(∑ i,D i j)=(P₁ j:ℤ)-P₀ j) (X : Accepted R₀ P₀ D) : Table R₁ P₁ := by
  refine ⟨fun i j => ((X.val.val i j:ℤ)+D i j).toNat,?_,?_⟩
  · intro i
    apply Int.natCast_inj.mp
    rw [Nat.cast_sum]
    simp_rw [Int.toNat_of_nonneg (X.property _ _)]
    rw [Finset.sum_add_distrib,← Nat.cast_sum,X.val.property.1,hR]
    ring
  · intro j
    apply Int.natCast_inj.mp
    rw [Nat.cast_sum]
    simp_rw [Int.toNat_of_nonneg (X.property _ _)]
    rw [Finset.sum_add_distrib,← Nat.cast_sum,X.val.property.2,hP]
    ring
lemma translate_cast (R₀ R₁ : I → ℕ) (P₀ P₁ : J → ℕ) (D : I → J → ℤ)
    (hR : ∀ i,(∑ j,D i j)=(R₁ i:ℤ)-R₀ i)
    (hP : ∀ j,(∑ i,D i j)=(P₁ j:ℤ)-P₀ j) (X : Accepted R₀ P₀ D) (i : I) (j : J) :
    ((translate R₀ R₁ P₀ P₁ D hR hP X).val i j:ℤ)=(X.val.val i j:ℤ)+D i j :=
  Int.toNat_of_nonneg (X.property i j)
omit [Fintype I] in
lemma reverse_rows (R₀ R₁ : I → ℕ) (D : I → J → ℤ)
    (hR : ∀ i,(∑ j,D i j)=(R₁ i:ℤ)-R₀ i) (i : I) :
    (∑ j,-D i j)=(R₀ i:ℤ)-R₁ i := by
  rw [Finset.sum_neg_distrib,hR]
  ring
omit [Fintype J] in
lemma reverse_columns (P₀ P₁ : J → ℕ) (D : I → J → ℤ)
    (hP : ∀ j,(∑ i,D i j)=(P₁ j:ℤ)-P₀ j) (j : J) :
    (∑ i,-D i j)=(P₀ j:ℤ)-P₁ j := by
  rw [Finset.sum_neg_distrib,hP]
  ring
def forward (R₀ R₁ : I → ℕ) (P₀ P₁ : J → ℕ) (D : I → J → ℤ)
    (hR : ∀ i,(∑ j,D i j)=(R₁ i:ℤ)-R₀ i)
    (hP : ∀ j,(∑ i,D i j)=(P₁ j:ℤ)-P₀ j) (X : Accepted R₀ P₀ D) :
    Accepted R₁ P₁ (fun i j => -D i j) := by
  refine ⟨translate R₀ R₁ P₀ P₁ D hR hP X,?_⟩
  intro i j
  rw [translate_cast]
  dsimp only
  omega
lemma forward_cast (R₀ R₁ : I → ℕ) (P₀ P₁ : J → ℕ) (D : I → J → ℤ)
    (hR : ∀ i,(∑ j,D i j)=(R₁ i:ℤ)-R₀ i)
    (hP : ∀ j,(∑ i,D i j)=(P₁ j:ℤ)-P₀ j) (X : Accepted R₀ P₀ D) (i : I) (j : J) :
    ((forward R₀ R₁ P₀ P₁ D hR hP X).val.val i j:ℤ)=(X.val.val i j:ℤ)+D i j :=
  translate_cast R₀ R₁ P₀ P₁ D hR hP X i j
def backward (R₀ R₁ : I → ℕ) (P₀ P₁ : J → ℕ) (D : I → J → ℤ)
    (hR : ∀ i,(∑ j,D i j)=(R₁ i:ℤ)-R₀ i)
    (hP : ∀ j,(∑ i,D i j)=(P₁ j:ℤ)-P₀ j) (X : Accepted R₁ P₁ (fun i j => -D i j)) :
    Accepted R₀ P₀ D := by
  refine ⟨translate R₁ R₀ P₁ P₀ (fun i j => -D i j)
    (reverse_rows R₀ R₁ D hR) (reverse_columns P₀ P₁ D hP) X,?_⟩
  intro i j
  rw [translate_cast]
  omega
lemma backward_cast (R₀ R₁ : I → ℕ) (P₀ P₁ : J → ℕ) (D : I → J → ℤ)
    (hR : ∀ i,(∑ j,D i j)=(R₁ i:ℤ)-R₀ i)
    (hP : ∀ j,(∑ i,D i j)=(P₁ j:ℤ)-P₀ j) (X : Accepted R₁ P₁ (fun i j => -D i j))
    (i : I) (j : J) :
    ((backward R₀ R₁ P₀ P₁ D hR hP X).val.val i j:ℤ)=(X.val.val i j:ℤ)-D i j := by
  change ((translate R₁ R₀ P₁ P₀ (fun i j => -D i j)
    (reverse_rows R₀ R₁ D hR) (reverse_columns P₀ P₁ D hP) X).val i j:ℤ)=_
  rw [translate_cast]
  rfl
def acceptedEquiv (R₀ R₁ : I → ℕ) (P₀ P₁ : J → ℕ) (D : I → J → ℤ)
    (hR : ∀ i,(∑ j,D i j)=(R₁ i:ℤ)-R₀ i)
    (hP : ∀ j,(∑ i,D i j)=(P₁ j:ℤ)-P₀ j) :
    Accepted R₀ P₀ D ≃ Accepted R₁ P₁ (fun i j => -D i j) where
  toFun := forward R₀ R₁ P₀ P₁ D hR hP
  invFun := backward R₀ R₁ P₀ P₁ D hR hP
  left_inv X := by
    apply Subtype.ext
    apply Subtype.ext
    funext i j
    apply Int.natCast_inj.mp
    change ((backward R₀ R₁ P₀ P₁ D hR hP (forward R₀ R₁ P₀ P₁ D hR hP X)).val.val i j:ℤ)=_
    rw [backward_cast,forward_cast]
    ring
  right_inv X := by
    apply Subtype.ext
    apply Subtype.ext
    funext i j
    apply Int.natCast_inj.mp
    change ((forward R₀ R₁ P₀ P₁ D hR hP (backward R₀ R₁ P₀ P₁ D hR hP X)).val.val i j:ℤ)=_
    rw [forward_cast,backward_cast]
    ring
theorem accepted_card_symmetric (R₀ R₁ : I → ℕ) (P₀ P₁ : J → ℕ) (D : I → J → ℤ)
    (hR : ∀ i,(∑ j,D i j)=(R₁ i:ℤ)-R₀ i)
    (hP : ∀ j,(∑ i,D i j)=(P₁ j:ℤ)-P₀ j) :
    Fintype.card (Accepted R₀ P₀ D)=Fintype.card (Accepted R₁ P₁ (fun i j => -D i j)) :=
  Fintype.card_congr (acceptedEquiv R₀ R₁ P₀ P₁ D hR hP)
end ContingencyTables.CompletionTranslation
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/TranslatedCompletionCounts.lean, lines 3, 7, 9, 11, 13-14, 16-17, 19-21, 23-25, 27-38, 40, 42
section
namespace OAI
namespace ContingencyTables.CompletionTranslation
open scoped BigOperators Classical
variable {X I J : Type*} [Fintype I] [Fintype J]
noncomputable def blockCount (R : X → Option I → ℕ) (P : X → Option J → ℕ) (x : X) : ℕ :=
  Fintype.card (Table (R x) (P x))
noncomputable def acceptedCount (R : X → Option I → ℕ) (P : X → Option J → ℕ) (x y : X) : ℕ :=
  Fintype.card (Accepted (R x) (P x) (between (R x) (R y) (P x) (P y)))
lemma blockCount_pos (R : X → Option I → ℕ) (P : X → Option J → ℕ)
    (htotal : ∀ x,(∑ i,R x i)=∑ j,P x j) (x : X) : 0 < blockCount R P x :=
  Fintype.card_pos_iff.mpr (table_nonempty (R x) (P x) (htotal x))
lemma acceptedCount_le (R : X → Option I → ℕ) (P : X → Option J → ℕ) (x y : X) :
    acceptedCount R P x y ≤ blockCount R P x :=
  Fintype.card_subtype_le _
/-- Reversibility uses the cardinality of actual accepted translations,
not a Metropolis weight-ratio oracle. -/
theorem acceptedCount_symmetric (R : X → Option I → ℕ) (P : X → Option J → ℕ)
    (htotal : ∀ x,(∑ i,R x i)=∑ j,P x j) (x y : X) :
    acceptedCount R P x y=acceptedCount R P y x := by
  have he := accepted_card_symmetric (R x) (R y) (P x) (P y)
    (between (R x) (R y) (P x) (P y))
    (between_rows (R x) (R y) (P x) (P y))
    (between_columns (R x) (R y) (P x) (P y) (htotal x) (htotal y))
  unfold acceptedCount
  rw [between_reverse (R x) (R y) (P x) (P y)]
  exact he
end ContingencyTables.CompletionTranslation
end OAI
end

-- source: openai/math fd4aeeb2 lean/OAI/Combinatorics/ContingencyTables/Transport/TranslatedCompletionChain.lean, lines 4, 8, 10-11, 13, 15-17, 19-26, 28-39, 41-52, 54-69, 71-86, 88, 90
section
namespace OAI
namespace ContingencyTables.CompletionTranslation
open scoped BigOperators Classical
open CommonBasesFPRAS
variable {X I J : Type*} [Fintype X] [Nonempty X] [Fintype I] [Fintype J]
noncomputable def completionMove (R : X → Option I → ℕ) (P : X → Option J → ℕ)
    (Adj : X → X → Prop) (β : ℝ) (x y : X) : ℝ :=
  if Adj x y then β*(acceptedCount R P x y:ℝ)/(blockCount R P x:ℝ) else 0
omit [Fintype X] [Nonempty X] in
lemma completionMove_nonnegative (R : X → Option I → ℕ) (P : X → Option J → ℕ)
    (Adj : X → X → Prop) (β : ℝ) (hβ : 0 ≤ β) (x y : X) :
    0 ≤ completionMove R P Adj β x y := by
  unfold completionMove
  split_ifs
  · exact div_nonneg (mul_nonneg hβ (Nat.cast_nonneg _)) (Nat.cast_nonneg _)
  · exact le_rfl
omit [Fintype X] [Nonempty X] in
lemma completionMove_le_proposal (R : X → Option I → ℕ) (P : X → Option J → ℕ)
    (htotal : ∀ x,(∑ i,R x i)=∑ j,P x j)
    (Adj : X → X → Prop) (β : ℝ) (hβ : 0 ≤ β) (x y : X) :
    completionMove R P Adj β x y ≤ if Adj x y then β else 0 := by
  unfold completionMove
  split_ifs
  · have hf : (0:ℝ) < blockCount R P x := by exact_mod_cast blockCount_pos R P htotal x
    have hc : (acceptedCount R P x y:ℝ) ≤ blockCount R P x := by exact_mod_cast acceptedCount_le R P x y
    apply (div_le_iff₀ hf).mpr
    exact mul_le_mul_of_nonneg_left hc hβ
  · exact le_rfl
omit [Nonempty X] in
lemma completionMove_row (R : X → Option I → ℕ) (P : X → Option J → ℕ)
    (htotal : ∀ x,(∑ i,R x i)=∑ j,P x j)
    (Adj : X → X → Prop) (β : ℝ) (hβ : 0 ≤ β) (D : ℕ)
    (hdegree : ∀ x,(Finset.univ.filter (Adj x)).card ≤ D)
    (hproposal : (D:ℝ)*β ≤ 1/2) (x : X) : ∑ y,completionMove R P Adj β x y ≤ 1/2 := by
  calc
    _ ≤ ∑ y,if Adj x y then β else 0 :=
      Finset.sum_le_sum (fun y _ => completionMove_le_proposal R P htotal Adj β hβ x y)
    _ = ((Finset.univ.filter (Adj x)).card:ℝ)*β := by rw [← Finset.sum_filter]; simp
    _ ≤ (D:ℝ)*β := mul_le_mul_of_nonneg_right (by exact_mod_cast hdegree x) hβ
    _ ≤ _ := hproposal
omit [Nonempty X] in
lemma completionMove_reversible (R : X → Option I → ℕ) (P : X → Option J → ℕ)
    (htotal : ∀ x,(∑ i,R x i)=∑ j,P x j)
    (Adj : X → X → Prop) (hsym : ∀ x y,Adj x y ↔ Adj y x) (β : ℝ) (x y : X) :
    ((blockCount R P x:ℝ)/MetropolisChain.normalizer (fun z => (blockCount R P z:ℝ)))*
      completionMove R P Adj β x y=
    ((blockCount R P y:ℝ)/MetropolisChain.normalizer (fun z => (blockCount R P z:ℝ)))*
      completionMove R P Adj β y x := by
  have hx : (blockCount R P x:ℝ)≠0 := ne_of_gt (by exact_mod_cast blockCount_pos R P htotal x)
  have hy : (blockCount R P y:ℝ)≠0 := ne_of_gt (by exact_mod_cast blockCount_pos R P htotal y)
  unfold completionMove
  by_cases ha : Adj x y
  · rw [ite_eq_left ha,ite_eq_left ((hsym x y).mp ha),acceptedCount_symmetric R P htotal x y]
    exact (div_mul_div_cancel₀' hx _ _).trans (div_mul_div_cancel₀' hy _ _).symm
  · rw [ite_eq_right ha,ite_eq_right ((hsym x y).not.mp ha)]
    simp only [mul_zero]
noncomputable def completionChain (R : X → Option I → ℕ) (P : X → Option J → ℕ)
    (htotal : ∀ x,(∑ i,R x i)=∑ j,P x j)
    (Adj : X → X → Prop) (hsym : ∀ x y,Adj x y ↔ Adj y x)
    (β : ℝ) (hβ : 0 ≤ β) (D : ℕ)
    (hdegree : ∀ x,(Finset.univ.filter (Adj x)).card ≤ D)
    (hproposal : (D:ℝ)*β ≤ 1/2) : FiniteChain X :=
  FiniteChain.ofMoves
    (fun x => (blockCount R P x:ℝ)/MetropolisChain.normalizer (fun z => (blockCount R P z:ℝ)))
    (completionMove R P Adj β)
    (fun x => div_pos (by exact_mod_cast blockCount_pos R P htotal x)
      (MetropolisChain.normalizer_pos _ (fun z => by exact_mod_cast blockCount_pos R P htotal z)))
    (by rw [← Finset.sum_div]; exact div_self (ne_of_gt
      (MetropolisChain.normalizer_pos _ (fun z => by exact_mod_cast blockCount_pos R P htotal z))))
    (completionMove_nonnegative R P Adj β hβ)
    (completionMove_row R P htotal Adj β hβ D hdegree hproposal)
    (completionMove_reversible R P htotal Adj hsym β)
end ContingencyTables.CompletionTranslation
end OAI
end

-- source: EcoDataLab d851f005 formal/Math115/ReducedSmallChain.lean, lines 9, 11-17, 19-20, 22-23, 25-26, 28-30, 32-35, 37-53, 215
section
namespace Math115.ReducedSmallChain
open OAI.ContingencyTables OAI.CommonBasesFPRAS
open scoped BigOperators Classical
open PhysicalCompletionFibres FirstPaperProfiles FirstPaperPhysicalMarginal
open PaddedCompletions CompletionCounts SmallContextCoordinates SmallContextFibres
open SmallContextEnumeration RowMajorEnumeration
open SmallGraphProfiles CompletionTranslation
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
noncomputable abbrev capacity (r : I → ℕ) (c : J → ℕ) (U L : ℕ) : I → J → ℕ :=
  paperCapacity (firstPaperSmall r c U) r (dimensionAllowance (I := I) (J := J)) L U
abbrev States (r : I → ℕ) (c : J → ℕ) (U L : ℕ) :=
  PhysicalStates (firstPaperSmall r c U) (capacity r c U L) r c L
noncomputable instance statesFintype (r : I → ℕ) (c : J → ℕ) (U L : ℕ) :
    Fintype (States r c U L) :=
  physicalStatesFintype (firstPaperSmall r c U) (capacity r c U L) r c L
omit [LinearOrder I] [LinearOrder J] in
lemma capacity_small (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (i : I) (j : J)
    (h : firstPaperSmall r c U i j = true) : capacity r c U L i j = U := by
  simp only [capacity, paperCapacity, h, ite_true]
/-- The source completion-chain constructor, with its physical graph and
dyadic proposal unchanged, now instantiated at explicit free `U,L`. -/
noncomputable def chain (r : I → ℕ) (c : J → ℕ) (U L : ℕ)
    [Nonempty (States r c U L)] (i₀ : LargeRows r U) (j₀ : LargeColumns c U) :
    FiniteChain (States r c U L) :=
  completionChain
    (referenceRows r c U L (capacity r c U L) i₀)
    (referenceColumns r c U L (capacity r c U L) j₀)
    (fun z => reference_totals r c U L (capacity r c U L) i₀ j₀ z
      (physical_paper_capacity _ r c _ L U dimension_le_allowance z))
    (physicalAdjacent r c U L (capacity r c U L) (capacity_small r c U L))
    (physicalAdjacent_symmetric r c U L (capacity r c U L) (capacity_small r c U L))
    (smallProposal (dimensionAllowance (I := I) (J := J)))
    ((smallProposal_bounds _ (by unfold dimensionAllowance; omega)).1.le)
    (5 * (dimensionAllowance (I := I) (J := J))^2 + 1)
    (physicalAdjacent_degree_allowance r c U L (capacity r c U L) (capacity_small r c U L))
    (smallProposal_degree _ (by unfold dimensionAllowance; omega))
end Math115.ReducedSmallChain
end

-- source: EcoDataLab d851f005 formal/Math115/ReducedAllSmallChain.lean, lines 9, 11-17, 19-20, 22-33, 146-152, 245
section
namespace Math115.ReducedAllSmallChain
open OAI.ContingencyTables OAI.CommonBasesFPRAS
open scoped BigOperators Classical
open ReducedSmallChain
open PhysicalCompletionFibres FirstPaperProfiles FirstPaperPhysicalMarginal
open PaddedCompletions CompletionCounts SmallContextCoordinates SmallContextFibres
open SmallContextEnumeration RowMajorEnumeration
open SmallGraphProfiles
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
/-- The source unit Metropolis construction on the actual reduced physical
graph: every valid proposal is accepted. -/
noncomputable def unitChain (r : I → ℕ) (c : J → ℕ) (U L : ℕ)
    [Nonempty (States r c U L)] : FiniteChain (States r c U L) :=
  MetropolisChain.chain (fun _ => 1) (fun _ => by norm_num)
    (physicalAdjacent r c U L (capacity r c U L) (capacity_small r c U L))
    (physicalAdjacent_symmetric r c U L (capacity r c U L) (capacity_small r c U L))
    (smallProposal (dimensionAllowance (I := I) (J := J)))
    ((smallProposal_bounds _ (by unfold dimensionAllowance; omega)).1.le)
    (5 * (dimensionAllowance (I := I) (J := J))^2 + 1)
    (physicalAdjacent_degree_allowance r c U L (capacity r c U L) (capacity_small r c U L))
    (smallProposal_degree _ (by unfold dimensionAllowance; omega))
/-- Choose a reference row and column when both exist; otherwise use the
unit chain on the same positive-weight physical state space. -/
noncomputable def selectedChain (r : I → ℕ) (c : J → ℕ) (U L : ℕ)
    [Nonempty (States r c U L)] : FiniteChain (States r c U L) :=
  if h : Nonempty (LargeRows r U) ∧ Nonempty (LargeColumns c U) then
    ReducedSmallChain.chain r c U L (Classical.choice h.1) (Classical.choice h.2)
  else unitChain r c U L
end Math115.ReducedAllSmallChain
end

-- source: EcoDataLab d851f005 formal/Math115/PhysicalStateNonempty.lean, lines 7, 9-14, 16-17, 19-43, 45-56, 58-110, 112-117, 146
section
namespace Math115.PhysicalStateNonempty
open OAI.ContingencyTables OAI.CommonBasesFPRAS
open scoped BigOperators Classical
open ReducedSmallChain ReducedAllSmallChain
open PhysicalCompletionFibres FirstPaperProfiles FirstPaperPhysicalMarginal
open PaddedCompletions CompletionCounts SmallContextCoordinates SmallContextFibres
open SmallContextEnumeration RowMajorEnumeration SmallGraphProfiles
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
/-- The literal source padding, with free `L`, also handles empty types. -/
noncomputable def paddedTable (small : I → J → Bool) (L : ℕ)
    {r : I → ℕ} {c : J → ℕ} (X : Table r c) :
    Table (fun i => r i + rowLargeCount small i * L)
      (fun j => c j + columnLargeCount small j * L) :=
  ⟨fun i j => X.val i j + if small i j then 0 else L, by
    constructor
    · intro i
      rw [Finset.sum_add_distrib, X.property.1]
      dsimp only
      unfold rowLargeCount
      rw [Finset.sum_mul]
      congr 1
      apply Finset.sum_congr rfl
      intro j _
      cases small i j <;> simp
    · intro j
      rw [Finset.sum_add_distrib, X.property.2]
      dsimp only
      unfold columnLargeCount
      rw [Finset.sum_mul]
      congr 1
      apply Finset.sum_congr rfl
      intro i _
      cases small i j <;> simp⟩
omit [LinearOrder I] [LinearOrder J] in
lemma small_entry_le (r : I → ℕ) (c : J → ℕ) (U : ℕ) (X : Table r c)
    (i : I) (j : J) (hs : firstPaperSmall r c U i j = true) : X.val i j ≤ U := by
  have hh : r i < U ∨ c j < U := by
    simpa only [firstPaperSmall, decide_eq_true_eq] using hs
  rcases hh with hr | hc
  · exact (entry_le_row X.property i j).trans (Nat.le_of_lt hr)
  · have hcol : X.val i j ≤ c j := by
      rw [← X.property.2 j]
      exact Finset.single_le_sum (f := fun i => X.val i j)
        (fun _ _ => Nat.zero_le _) (Finset.mem_univ i)
    exact hcol.trans (Nat.le_of_lt hc)
/-- An ordinary table supplies an actual positive-weight physical state.
No positivity of the margins or lower bound on `U,L` is needed. -/
theorem states_nonempty_of_table (r : I → ℕ) (c : J → ℕ) (U L : ℕ) (X : Table r c) :
    Nonempty (States r c U L) := by
  let small := firstPaperSmall r c U
  let B := capacity r c U L
  let Y := paddedTable small L X
  have hB : ∀ i j, small i j = true → B i j = U := capacity_small r c U L
  have hR : ∀ i, smallRow small Y.val i ≤ r i := by
    intro i
    calc
      _ = ∑ j, if small i j then X.val i j else 0 := by
        apply Finset.sum_congr rfl
        intro j _
        cases hs : small i j <;> simp [Y, paddedTable, hs]
      _ ≤ ∑ j, X.val i j := Finset.sum_le_sum (fun j _ => by split_ifs <;> omega)
      _ = _ := X.property.1 i
  have hC : ∀ j, smallColumnView small Y.val j ≤ c j := by
    intro j
    calc
      _ = ∑ i, if small i j then X.val i j else 0 := by
        apply Finset.sum_congr rfl
        intro i _
        cases hs : small i j <;> simp [Y, paddedTable, hs]
      _ ≤ ∑ i, X.val i j := Finset.sum_le_sum (fun i _ => by split_ifs <;> omega)
      _ = _ := X.property.2 j
  have hY : ∀ i j, small i j = true → Y.val i j ≤ U := by
    intro i j hs
    change X.val i j + (if small i j then 0 else L) ≤ U
    simpa only [hs, ite_true, Nat.add_zero] using small_entry_le r c U X i j hs
  let x : Cells small → Fin (U + 1) :=
    fun a => ⟨Y.val a.val.1 a.val.2, Nat.lt_succ_of_le (hY _ _ a.property)⟩
  let p : Profiles small B :=
    ⟨choiceProfile small B U hB x, Or.inl (choiceProfile_balanced small B U hB x)⟩
  let Z : CompletionFibre small B r (fun i => r i + rowLargeCount small i * L)
      c (fun j => c j + columnLargeCount small j * L) (naturalProfile p.val) := by
    refine ⟨⟨(Y.val, Y.val), Y.property⟩, hR, hC, ?_, ?_, ?_⟩
    · intro i j hs
      constructor
      · rfl
      · change Y.val i j = B i j - (U - Y.val i j)
        rw [hB i j hs, Nat.sub_sub_self (hY i j hs)]
    · intro _ _ _
      rfl
    · intro i j _
      exact paper_residual_capacity r c (dimensionAllowance (I := I) (J := J)) L U
        dimension_le_allowance ⟨Y, hR, hC⟩ i j
  have hp : 0 < hardMarginal small B r c L (naturalProfile p.val) := by
    rw [hardMarginal_eq_fibre_card small B r c L _ (naturalProfile_bounded p.val)]
    exact_mod_cast Fintype.card_pos_iff.mpr (show Nonempty (CompletionFibre small B r
      (fun i => r i + rowLargeCount small i * L) c
      (fun j => c j + columnLargeCount small j * L) (naturalProfile p.val)) from ⟨Z⟩)
  exact ⟨⟨p, hp⟩⟩
/-- Equal ordinary total margins discharge the chain's state-nonemptiness
premise, including empty row or column types. -/
theorem states_nonempty (r : I → ℕ) (c : J → ℕ) (U L : ℕ)
    (htotal : ∑ i, r i = ∑ j, c j) : Nonempty (States r c U L) := by
  obtain ⟨X⟩ := table_nonempty r c htotal
  exact states_nonempty_of_table r c U L X
end Math115.PhysicalStateNonempty
end

-- source: EcoDataLab d851f005 formal/Math115/IdealOracleScales.lean, lines 12, 14-16, 18-19, 108-109, 118-119, 121-122, 165-168, 187-192, 205
section
namespace Math115.IdealOracleScales
open OAI.ContingencyTables OAI.CommonBasesFPRAS
open CompletionCounts SmallGraphProfiles
open scoped BigOperators Classical
def idealL (d : ℕ) : ℕ := 3 * d
def idealU (d : ℕ) : ℕ := 5 * d ^ 3
universe u
variable {I J : Type u} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
noncomputable abbrev cutoff : ℕ := idealU (dimensionAllowance (I := I) (J := J))
noncomputable abbrev padding : ℕ := idealL (dimensionAllowance (I := I) (J := J))
abbrev IdealStates (r : I → ℕ) (c : J → ℕ) :=
  ReducedSmallChain.States r c (cutoff (I := I) (J := J)) (padding (I := I) (J := J))
/-- Select the reference branch when possible and the unit branch otherwise. -/
noncomputable def selectedChain (r : I → ℕ) (c : J → ℕ) [Nonempty (IdealStates r c)] :
    FiniteChain (IdealStates r c) :=
  ReducedAllSmallChain.selectedChain r c _ _
/-- Equal ordinary totals supply a positive state at the chosen ideal scales. -/
noncomputable def feasibleChain (r : I → ℕ) (c : J → ℕ)
    (htotal : ∑ i, r i = ∑ j, c j) : FiniteChain (IdealStates r c) := by
  letI := PhysicalStateNonempty.states_nonempty r c (cutoff (I := I) (J := J))
    (padding (I := I) (J := J)) htotal
  exact selectedChain r c
end Math115.IdealOracleScales
end

/-! The race statement (Big O Speedrun). `Bound p A` says: for all finite linearly ordered index types, all natural
margins `r`, `c` with equal totals, and every real function `H` on the states of EcoDataLab's feasible ideal chain,
the variance of `H` is at most `A * d^p` times its energy, where `d = dimensionAllowance = 10 + (m+1)(n+1)`. So the
inverse spectral gap of the chain is at most `A * d^p`. EcoDataLab proves `Bound 17 80000`
(Math115.IdealRepairRefinement.feasibleChain_poincare_d17_refined). A submission lowers `p`, then `A` (verifier #371). -/
namespace BigOSpeedrun.ContingencyTables

open OAI.ContingencyTables OAI.CommonBasesFPRAS OAI.ContingencyTables.CompletionCounts
open Math115.IdealOracleScales
open scoped BigOperators

def Bound (p : ℕ) (A : ℚ) : Prop :=
  ∀ {I J : Type} [Fintype I] [Fintype J] [LinearOrder I] [LinearOrder J]
    (r : I → ℕ) (c : J → ℕ) (htotal : ∑ i, r i = ∑ j, c j) (H : IdealStates r c → ℝ),
    (feasibleChain r c htotal).variance H ≤
      ((A : ℝ) * (dimensionAllowance (I := I) (J := J) : ℝ) ^ p) * (feasibleChain r c htotal).energy H

end BigOSpeedrun.ContingencyTables
