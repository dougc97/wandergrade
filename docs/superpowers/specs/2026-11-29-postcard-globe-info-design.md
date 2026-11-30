# Postcard: globe beside the words, ⓘ with the facts (round 18)

Short design, 2026-11-29. This changes the Top Picks postcard (round 12, docs/superpowers/specs/2026-11-26-top-picks-postcard-design.md) and replaces the postcard half of round 16's pick "1A badge on the postcard photo" (docs/superpowers/specs/2026-11-27-globes-design.md).

## Doug's words (2026-11-29, looking at Taiwan's postcard at desktop width)
> "for the postcard, the 'i' is too far off to the right side (not sure if it's supposed to be right after the '58% cheaper than the US'). and the globe should be moved off the image and to the blank space on the right half of the postcard"

## What changes
1. **The facts' ⓘ moves next to the facts.**
   - Today it's the last item of the buttons row with `margin-left: auto`, so on a wide card it sits far right, alone.
   - It explains all three facts (💰 price, 🛂 entry, 🧳 days or 📅 months), so it goes **at the end of the facts line, right after the last fact**, still one ⓘ with the same tip.
   - **My call:** the end of the line, not right after the price fact, because the tip covers every fact.
2. **The globe badge leaves the photo.**
   - **From 601px** (photo beside the words), it sits in the card's empty right-hand space. It's vertically centred, right of the words and left of the ✕, and larger than the 72px corner badge (**my call:** about 96–112px, whatever fits the card's height without making it taller).
   - The photo goes back to a plain photo, with no badge and no 78px left padding.
3. **Phones (≤600px, stacked card): my call — the globe stays on the photo strip's corner**, as now. A stacked card has no empty right half, and moving it under the words would make the card taller.

## Rules that still hold
- Nothing moves while the card opens or fills in: the globe has a fixed box from first paint, and the ⓘ never adds a line or changes the card's height at any width. That includes ≤760px, where facts go one per line.
- **Map cards** (Currency/advisory maps, full-screen map card, `.pcmap`) have no globe. Their ⓘ follows the same "with the facts" rule only if it fits their wrapped facts layout without a height change. If it doesn't, they keep theirs, and the report says so.
- The ⓘ stays a real tip target: tap or keyboard, read once by screen readers, tap target at least 24px.
- Light and dark themes both checked.
- Never touch drawMap, startGlobe or drawGlobe. The badge uses round 16's globe module (globeBadge/globeDraw).
