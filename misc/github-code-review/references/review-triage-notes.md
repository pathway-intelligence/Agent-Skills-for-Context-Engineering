# Review triage notes

Use this when a review dump mixes real bugs, security notes, and performance concerns.

## Triage shape

1. Verify each claim against the actual diff/code before accepting it.
2. Classify each item:
   - Necessary before merge: correctness bug, security issue introduced/worsened by the PR, or a regression with a small direct fix.
   - Already handled: protected by existing helper or production-only sanitization.
   - Pre-existing: real smell, but present on the base branch; do not drag it into the PR unless the user asks.
   - Future scaling/infra: valid concern but not a blocker for the current ICP/scope.
3. Fix only the necessary items when the user asks for necessary fixes. Avoid scope creep.
4. Add/adjust focused regression tests for the exact bug. Then run the smallest relevant targeted suite plus the build if imports/routes changed.

## Example pitfall from Pathway `/issues`

For read-time issue freshness on `sku_link`, do not only track whether an ingredient exists anywhere. An issue is scoped to its parent dish. If the ingredient was removed from the parent dish but still exists in another recipe, the specific issue is moot and should resolve.

Robust context:
- `ingredientInRecipes`: ingredient IDs appearing in any recipe row.
- `dishIngredientPresent`: `ingredientId::dishId` pairs still present.
- `dishIngredientLinked`: `ingredientId::dishId` pairs where all rows in that dish are linked.

Predicate order:
1. Missing entity ID: stay open.
2. Ingredient no longer in any recipe: resolve moot.
3. Ingredient no longer in this parent dish: resolve moot.
4. Ingredient still in parent dish: resolve only when all parent-dish rows are linked.

Test all four cases, especially the edge case: linked/present elsewhere but removed from parent dish.