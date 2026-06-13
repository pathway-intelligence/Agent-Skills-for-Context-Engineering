# Lucide food-themed icons for Patty mobile

Use this when the user wants Patty mobile icons to feel restaurant/food-themed while staying restrained and coherent.

## Preferred package

`lucide-react-native` works well for Expo/React Native because it uses the same line-icon grammar across food, navigation, documents, and app actions.

Install when not already present:

```bash
cd mobile-app
npm install lucide-react-native@latest
```

Then validate:

```bash
npm run typecheck
npm run lint
npm test
```

## Known-good icon mapping

Implemented/approved direction from the mobile Patty menu session:

- `Hamburger` — top-left menu affordance. It is both literally food and an obvious hamburger/menu cue.
- `ConciergeBell` — new conversation / “order up”. Better than a generic pencil when the cluster is food-themed.
- `ReceiptText` — Files entry point, invoices, generated docs.

Good candidates for future visible UI if more theming is needed:

- `Sandwich` — generic food/menu item.
- `CookingPot` — kitchen/prep/work in progress.
- `UtensilsCrossed` — restaurant context/general food action.
- `ChefHat` — Patty/GM/assistant identity, use sparingly.
- `Store` — business/location switcher.
- `ShoppingBasket` or `ShoppingCart` — purchases/procurement only, not chat files.
- `Camera` / `ImagePlus` — attachment upload if clarity beats food theming.

## Review pattern

When icon legibility/taste matters, generate a temporary HTML preview and open it in Vivaldi before pushing. Show each icon at:

- Large review size, around 96–112 px.
- In-app sizes, commonly 32 / 24 / 18 px.

For Lucide icons, paths can be read from:

`mobile-app/node_modules/lucide-react-native/dist/esm/icons/<icon-slug>.mjs`

Example slugs:

- `hamburger.mjs`
- `concierge-bell.mjs`
- `receipt-text.mjs`
- `cooking-pot.mjs`
- `utensils-crossed.mjs`

## Pitfalls

- Do not claim a custom SVG is from Iconoir/Lucide unless it actually comes from that package. Local files like `src/components/icons/Iconoir.tsx` may be only a hand-written wrapper, not the upstream package.
- Do not mix a few food icons with unrelated generic icons in the same visible menu cluster. If one row uses food metaphors, make the nearby rows coherent too.
- Do not over-theme every icon. Keep utility/clarity first; food flavor is seasoning, not the meal.
