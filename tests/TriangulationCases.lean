import Triangulation
open Geometry

/- The first two candidates hit the extra vertex on the diagonal.
   The third is the first legal choice. -/
example : seek [] [(0,0),(4,0),(4,4),(2,2),(0,4)] =
    some (((4,0),(4,4),(2,2)), [(0,0),(4,0),(2,2),(0,4)]) := by decide +kernel

example : seek [] [(0,0),(2,0),(2,2),(0,2)] =
    some (((0,2),(0,0),(2,0)), [(2,0),(2,2),(0,2)]) := by decide +kernel

/- Touch, proper crossing, collinear overlap and a legal adjacent corner. -/
example : validPair ((0,0),(4,0)) ((2,0),(3,1)) = false ∧
    validPair ((0,0),(4,4)) ((0,4),(4,0)) = false ∧
    validPair ((0,0),(4,0)) ((5,0),(2,0)) = false ∧
    validPair ((0,0),(4,0)) ((4,0),(4,2)) = true := by decide +kernel

/- This fan conserves area, has only positive turns and balances every
   diagonal. Its first and last triangles overlap. Rotate the contour so
   that its lexicographically least vertex is already first. -/
def crossed : List Point := [(-3,-6),(3,1),(0,0),(6,0),(-3,6)]
def overlap : List Triangle :=
  [((0,0),(6,0),(-3,6)), ((0,0),(-3,6),(-3,-6)), ((0,0),(-3,-6),(3,1))]
example : Balanced crossed overlap := by
  refine ⟨[((0,0),(-3,6)), ((0,0),(-3,-6))], ?_⟩
  decide +kernel
example : minimumFirst crossed ∧ (overlap.map twice).sum = area crossed ∧
    overlap.all (fun t => decide (0 < twice t)) ∧
    pairs validPair (contour crossed) = false ∧ pairs apart overlap = false ∧
    (overlap.filter (contains 10 (10,1))).length = 2 := by decide +kernel

/- A different diagonal gives the same square with the same volume.
   Only the first available ear matches the native traversal. -/
def square : List Point := [(0,0),(2,0),(2,2),(0,2)]
def lower : Triangle := ((0,2),(0,0),(2,0))
def upper : Triangle := ((2,0),(2,2),(0,2))
def other : List Triangle := [((0,0),(2,0),(2,2)), ((0,0),(2,2),(0,2))]
example : pairs apart other ∧ replay square other = false ∧
    replay square [lower,upper] := by decide +kernel

/- On the diagonal the strict count is zero, and the half-open rule
   selects exactly the upper triangle. Include a nonintegral query. -/
example : [lower,upper].filter (contains 1 (1,1)) = [] ∧
    [lower,upper].filter (covers 1 (1,1)) = [upper] ∧
    [lower,upper].filter (covers 1 (0,0)) = [lower] ∧
    [lower,upper].filter (covers 1 (2,2)) = [] ∧
    [lower,upper].filter (covers 3 (1,2)) = [lower] ∧
    [lower,upper].filter (covers 3 (1,5)) = [upper] := by decide +kernel

example : Convex square := by simp [square, Convex, turn]
example : triangulate square = some [lower,upper] := by decide +kernel
example : triangulate panel = some panelTriangles := by decide +kernel
example : triangulate [(0,0),(1,0),(2,0),(3,0)] = none := by decide +kernel

#print axioms Geometry.triangulate_iff
#print axioms Geometry.convexComplete
#print axioms Geometry.verify
