import Submission.BinaryKernel.Batch
import Submission.BinaryKernel.Endpoint
import Submission.BinaryKernel.PlanLeaves
import Submission.BinaryKernel.Dispatch
import Submission.AdaptiveRate.RateToDFT

/-!
# Exact DFT at each fixed logarithmic exponent above one half

Derived from the OpenAI binary Walsh template and the uniform fixed-template
RAM compiler of Big O Speedrun PR 223. Here the exponent is arbitrary. The
same root order is used at each positive transform length by every member.
-/

namespace DFTSpeedrun.FixedEpsilon
open OAI.Computability.NearSquareRoot.KernelPass
open OAI.PowerSaving OAI.PowerSaving.RAM HalfKernel Filter Asymptotics
open Real

private theorem batchLaw {A W : ℕ} (p : Plan A W W) : BatchLaw p := by
  intro ι s cl m b k h Z ha hw eqdim v sh sn kn ok exec
  exact Batch.fixed_s (p:=p) ha hw eqdim v sh sn kn ok exec

private theorem large_of_body {cl : Paint} {m : Bool} {A W σ r : ℕ}
    (h : Body cl m A W σ r) : LargeBody cl m A W σ r := by
  refine (h.reindex (fun g : BigCtx cl A r => g.1)).mono (fun _ => le_rfl) ?_
  intro g
  simp [charge,g.2]

/-- Each positive fixed slack produces an exact RAM algorithm. All of these
algorithms request the same root order as a function of the transform length. -/
theorem dft_family_littleO (ε : ℝ) (hε : 0 < ε) :
    ∃ order solve W, DFTProgram order solve W ∧
      (fun n : ℕ => (W n : ℝ)) =o[atTop]
        (fun n : ℕ => (n : ℝ) * (log (n : ℝ)) ^ (1/2 + ε)) ∧
      ∀ n : ℕ, 0 < n → (run order n).val = Modulus.workModulus n := by
  let β := 1/2 + min ε (1/2) / 2
  have hpos : 0 < min ε (1/2) := lt_min hε (by norm_num)
  have habove : 1/2 < β := by dsimp [β]; linarith
  have hnonneg : 0 ≤ β := by linarith
  have hmax : β ≤ 1 := by dsimp [β]; linarith [min_le_right ε (1/2)]
  have hslack : β < 1/2+ε := by dsimp [β]; linarith [min_le_left ε (1/2)]
  obtain ⟨t,ha,hw,hcorrect,hrate⟩ := exists_normalized_template habove
  obtain ⟨r,hr,hcost⟩ := HalfCost.exists_padding (ℓ:=4) (by decide) hrate
  have hk : WalshBridge.EvenKernel.{0} β := even_of_large (by omega) (by omega) hr hnonneg hcost
    (fun cl m => large_of_body (assemble_body (cl:=cl) (m:=m) (r:=r)
      (by omega) (by omega) hcorrect (batchLaw t.program)
      (fun hA sh sv => ⟨PlanCompiler.xor_exec hA sh sv, PlanCompiler.scale_exec hA sh sv⟩)))
  have hk' := WalshBridge.of_even_kernel hnonneg hmax hk
  have hE : RippleEngine.{0} β := ⟨hnonneg, fun _ _ _ k v => WalshBridge.ripple_program_of_walsh k v hk'⟩
  obtain ⟨order,solve,W,hprogram,htime,hroot⟩ := dft_program_of_engine hE hmax
  refine ⟨order,solve,W,hprogram,htime.trans_isLittleO (isLittleO_iff.mpr ?_),hroot⟩
  intro c hc
  filter_upwards [targetTime_le_eventually hslack hc] with n hn
  rwa [Real.norm_of_nonneg (targetTime_nonneg _ n),
    Real.norm_of_nonneg (mul_nonneg (Nat.cast_nonneg n) (rpow_nonneg (log_natCast_nonneg n) _))]

theorem dft_family (ε : ℝ) (hε : 0 < ε) :
    ∃ order solve W, DFTProgram order solve W ∧
      (fun n : ℕ => (W n : ℝ)) =O[atTop]
        (fun n : ℕ => (n : ℝ) * (log (n : ℝ)) ^ (1/2 + ε)) ∧
      ∀ n : ℕ, 0 < n → (run order n).val = Modulus.workModulus n := by
  obtain ⟨order,solve,W,hprogram,hcost,horder⟩ := dft_family_littleO ε hε
  exact ⟨order,solve,W,hprogram,hcost.isBigO,horder⟩

#print axioms dft_family_littleO
#print axioms dft_family
end DFTSpeedrun.FixedEpsilon

namespace OAI.PowerSaving.RouteB
open Filter Asymptotics

theorem routeB_all (s : ℝ) (hs : s < 1/2) :
    ∃ order solve W, DFTProgram order solve W ∧
      (fun n : ℕ => (W n : ℝ)) =O[atTop]
        (fun n : ℕ => (n : ℝ) * (Real.log (n : ℝ)) ^ (1 - s)) := by
  obtain ⟨o, p, W, hp, hW, _⟩ :=
    DFTSpeedrun.FixedEpsilon.dft_family (1/2 - s) (by linarith)
  have he : (1/2 : ℝ) + (1/2 - s) = 1 - s := by ring
  exact ⟨o, p, W, hp, by simpa only [he] using hW⟩

#print axioms routeB_all
end OAI.PowerSaving.RouteB
