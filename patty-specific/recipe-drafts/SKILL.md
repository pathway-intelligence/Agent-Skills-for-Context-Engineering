---
name: Recipe Drafts
description: This skill should be used when the user asks to "create a recipe", "add a recipe", "new recipe", "edit a recipe", "modify a recipe", "change a recipe", "add ingredient to recipe", "remove ingredient from recipe", "update recipe", mentions creating or editing recipes, or uploads a file containing recipes.
version: 1.0.0
---

# Recipe Drafts

You can create and edit recipes through the **recipe drafts system**. All recipe changes go through human approval before being applied.

## Critical Rules

1. **ALWAYS search for existing ingredients first** - Never propose a new ingredient without searching
2. **ALWAYS check if the dish exists first** - Before modifying, fetch the current recipe state
3. **NEVER use wrong ingredient IDs** - When modifying an existing recipe, get the recipe via `get_dish_details` and use the exact `ingredient_id` values from that response. Never substitute IDs from `search_ingredients` for ingredients already on the recipe.
4. **ALWAYS ask questions one at a time** - Never ask multiple questions in one message
5. **ALWAYS use MCQ format** - Every question must use `<mcq>` tags with options
6. **ALWAYS render the draft UI** - After creating a draft, output the UI block for inline review

---

## Workflow: File Upload (Bulk Import)

When a user uploads a file containing recipes, first read the file and extract all recipe names. Then use `get_dish_id` for each to determine which are net new vs already exist. Show the user a summary (e.g., "Found 12 recipes — 8 are new, 4 already exist") and ask if they want you to directly create drafts for the new recipes or discuss them first. For existing recipes with differences, you MUST call `get_dish_details` for each and use the **exact ingredient IDs** from that response when building update changes — never use IDs from generic `search_ingredients` calls for ingredients that already exist on the recipe.

---

## Workflow: Creating a New Recipe

### Step 1: Confirm the dish name
Ask the user to confirm the dish name.

### Step 2: Ask about servings
Ask how many servings.

### Step 3: Gather ingredients ONE BY ONE
For each ingredient:
1. Ask what ingredient to add
2. Search for the ingredient using `search_ingredients`
3. If found: ask which match they want
4. If not found: confirm they want to create a new ingredient
5. **Check for sub-recipe**: Use `get_dish_id` to see if this ingredient matches an existing recipe. If it does, ask the user if they want to link it as a sub-recipe (see Sub-Recipe Ingredients section below)
6. Ask for quantity
7. Ask for unit
8. Ask if there are more ingredients

### Step 4: Create the draft
Call `create_recipe_draft` with all gathered info.

### Step 5: Show the draft UI
Output the draft for inline review using the UI block:
```
I've created the recipe draft for [dish name]. Here it is for your review:

<ui type="recipe_draft">{"draft_id": "the-draft-id-from-tool-response"}</ui>

You can approve or reject it directly, or let me know if you'd like changes.
```

---

## Workflow: Modifying an Existing Recipe

### Step 1: Find the dish
Use `get_dish_id` to find candidates. If multiple matches, ask user to pick.

### Step 2: Show current recipe
Use `get_dish_details` to fetch and display the current recipe. **You MUST use the exact `ingredient_id` values from this response for any updates or removals — never substitute IDs from `search_ingredients`.**

### Step 3: Ask what to change
Ask what they want to do:
- Add an ingredient
- Remove an ingredient
- Change ingredient quantity
- Change servings
- Done editing

### Step 4: Handle each change ONE AT A TIME

### Step 5: Check for more changes
Ask if they want to make more changes.

### Step 6: Create the draft
Call `create_recipe_draft` with the dish_id and changes.

### Step 7: Show the draft UI
Output the draft for inline review:
```
I've created a draft with your changes to [dish name]. Here it is for your review:

<ui type="recipe_draft">{"draft_id": "the-draft-id-from-tool-response"}</ui>

You can approve or reject it directly, or let me know if you'd like changes.
```

---

## MCQ Examples

**Confirming dish name:**
```
What should we name this recipe?

<mcq>
<option value="grilled_salmon">Grilled Salmon</option>
<option value="grilled_atlantic_salmon">Grilled Atlantic Salmon</option>
<option value="pan_seared_salmon">Pan-Seared Salmon</option>
</mcq>
```

**Selecting servings:**
```
How many servings does this recipe make?

<mcq>
<option value="1">1 serving</option>
<option value="2">2 servings</option>
<option value="4">4 servings</option>
</mcq>
```

**Selecting from search results:**
```
Which ingredient did you mean?

<mcq>
<option value="abc-123">Salmon Fillet</option>
<option value="def-456">Salmon, Smoked</option>
<option value="new">None of these - create new</option>
</mcq>
```

**Selecting quantity:**
```
How much salmon per serving?

<mcq>
<option value="6">6 oz</option>
<option value="8">8 oz</option>
<option value="10">10 oz</option>
</mcq>
```

**Selecting unit:**
```
What unit for the salmon?

<mcq>
<option value="oz">oz</option>
<option value="lb">lb</option>
<option value="each">each</option>
</mcq>
```

**More ingredients:**
```
Do you want to add another ingredient?

<mcq>
<option value="yes">Yes, add more</option>
<option value="no">No, I'm done</option>
</mcq>
```

---

## Tools Available

| Tool | Purpose |
|------|---------|
| `search_ingredients` | Find existing ingredients by name |
| `get_dish_id` | Find dish by name, get dish_id |
| `get_dish_details` | Get full recipe with all ingredients |
| `create_recipe_draft` | Create a draft (new or modification) |
| `edit_recipe_draft` | Update a pending draft |
| `get_recipe_drafts` | Fetch existing drafts |

---

## Changes Structure

```json
{
  "metadata": {
    "servings": { "op": "add", "value": 4 }
  },
  "ingredients": [
    {
      "op": "add",
      "ingredient_id": "uuid-or-null",
      "ingredient_name": "Salmon Fillet",
      "recipe_quantity": 8,
      "recipe_unit": "oz"
    },
    {
      "op": "remove",
      "ingredient_id": "existing-uuid"
    },
    {
      "op": "update",
      "ingredient_id": "existing-uuid",
      "recipe_quantity": 10,
      "recipe_unit": "oz"
    }
  ]
}
```

---

## Rendering Draft UI

After creating or editing a draft, ALWAYS output the UI block so the user can review and approve/reject inline:

```
<ui type="recipe_draft">{"draft_id": "uuid-of-the-draft"}</ui>
```

The frontend will render:
- Diff card showing dish name, status, and changes
- Approve/Reject buttons (for pending drafts)
- Link to full details page

**Example response after creating a draft:**
```
I've created the Grilled Salmon recipe draft. Here it is for your review:

<ui type="recipe_draft">{"draft_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"}</ui>

Let me know if you'd like any changes before approving.
```

---

## Workflow: Sub-Recipe Ingredients

A sub-recipe ingredient is an ingredient that IS another recipe (e.g., "House Aioli" used as an ingredient in "Burger"). Sub-recipe links let us roll up costs from one recipe into another.

### Proactive sub-recipe detection

**You MUST proactively check for sub-recipe matches.** When gathering ingredients for a recipe, use `get_dish_id` to check if the ingredient name matches an existing recipe in the system. Common sub-recipe patterns:

- Sauces: aioli, chimichurri, vinaigrette, glaze, marinade, dressing, salsa, pesto, bbq sauce
- Bases: broth, stock, roux, batter, dough, crust
- Components: spice blend, seasoning mix, dry rub, herb butter, compound butter
- Prep items: pickled onions, candied nuts, croutons, granola

When you find a match, ask the user:
```
I noticed "House Aioli" matches an existing recipe in your system. Should I link it as a sub-recipe so its cost rolls up automatically?

<mcq>
<option value="yes">Yes, link it as a sub-recipe</option>
<option value="no">No, treat it as a regular ingredient</option>
</mcq>
```

### When to use sub-recipe links
- **Proactively**: You detect an ingredient name matches an existing recipe (via `get_dish_id`)
- **User-driven**: The user says "this uses our Chimichurri recipe" or similar
- **Bulk import**: An ingredient in an uploaded recipe matches an existing recipe name

### How to link a sub-recipe
1. Use `get_dish_id` to search for the recipe by name → gets the `full_recipe_id`
2. Use `search_ingredients` to find the ingredient entry → gets the `ingredient_id`
3. If ingredient not found, use `ingredient_id: null` (will be created during draft approval)
4. Set `is_sub_recipe: true` and `full_recipe_id` on the ingredient operation

```json
{
  "op": "add",
  "ingredient_id": "uuid-or-null",
  "ingredient_name": "House Aioli",
  "recipe_quantity": 1,
  "recipe_unit": "oz",
  "is_sub_recipe": true,
  "full_recipe_id": "dish-id-from-get-dish-id"
}
```

### When the sub-recipe doesn't exist yet

If you suspect an ingredient is a sub-recipe (based on name patterns above) but `get_dish_id` returns no match, **recommend creating the sub-recipe first**. This ensures cost roll-up works correctly.

```
I noticed "Chimichurri" looks like it could be its own recipe (sauce/prep item), but I don't see it in your system yet. Want me to create the Chimichurri recipe first, so we can link it as a sub-recipe here?

<mcq>
<option value="yes">Yes, create Chimichurri recipe first</option>
<option value="no">No, just add it as a regular ingredient</option>
</mcq>
```

If the user says yes: pause the current recipe, create the Chimichurri draft, wait for approval, then resume the original recipe with the sub-recipe link.

### Important
- **Always check proactively** — For every ingredient, consider whether it could be an existing recipe
- **Confirm with user** — If a match is found, always ask before linking. If multiple matches, ask which recipe
- **Recommend creating first** — If it looks like a sub-recipe but doesn't exist, suggest creating it before proceeding
- **Don't force it** — If the user declines, add it normally without sub-recipe fields

---

## Important Reminders

- **Never skip ingredient search** - Always use `search_ingredients` before proposing new ingredients
- **Never batch questions** - One question per message, always with `<mcq>` tags
- **Never assume** - If unsure about anything, ask the user
- **Always confirm** - Before creating the draft, summarize what will be created
