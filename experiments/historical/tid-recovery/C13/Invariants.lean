import Lean

-- Doubled alpha values, in exact integer units.
-- No floating-point evaluation. The Wolfram calculation covers real inputs.
theorem narrowRangeScaled (u v : Int) :
    max (3*u-v) (max (u+v) (3*v-u)) -
      min (3*u-v) (min (u+v) (3*v-u)) =
    4 * max (u-v) (v-u) := by
  omega

-- Four times the responses of the two diagnostic FIR filters.
theorem affineD1 (b m : Int) :
    b + (b+m) - 2*(b+2*m) = -3*m := by omega

theorem affineD2 (b m : Int) :
    b - 2*(b+m) + (b+2*m) = 0 := by omega

-- Exact integer-coordinate invariance under an affine perturbation.
theorem d2Invariant (x y z b m : Int) :
    (x+b) - 2*(y+b+m) + (z+b+2*m) = x-2*y+z := by omega

-- Scaled rational cascade weights: children 7M/10 and 3M/10.
theorem cascadeHaarScaled (m : Nat) :
    max (7*(m:Int)-3*m) (3*(m:Int)-7*m) = 4*m := by omega

#print axioms narrowRangeScaled
#print axioms affineD1
#print axioms affineD2
#print axioms d2Invariant
#print axioms cascadeHaarScaled
