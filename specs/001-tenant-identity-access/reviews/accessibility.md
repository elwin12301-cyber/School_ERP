# Accessibility Review: Tenant Foundation, Login and Roles

**Date**: 2026-12-30 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No known failures. SC-008 still needs a person to test with a screen reader and a real
phone before release.

## What was checked

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | 7 screens before sign-in, 12 customer screens, 5 dialogs, 5 platform screens | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling | The same screens | Normal text, then every text doubled and set right to left |
| Keyboard only | Sign-in with code, adding a colleague, opening and closing a dialog | Desktop browser, no mouse |
| Appearance | Main screens | Screenshots viewed on desktop and phone, light and dark |

These checks are in `e2e/tests/accessibility.spec.ts` and run with `npm --prefix e2e test`.

## Corrected during the review

| Problem | Correction |
|---|---|
| Some buttons had a spoken name that did not contain their visible text | Spoken names now include it |
| The page heading took focus from the first field | The field keeps focus |
| A field error disappeared as focus left the field, which moved the button and lost the click | The error clears at the first keystroke |
| The "Show" password button wrapped onto two lines | It stays on one line |

## Not checked

- Any screen reader (NVDA, TalkBack or VoiceOver).
- A real phone. Phone results come from Chromium imitating a Pixel 7, not Safari or Firefox.
- 200% and 400% browser zoom, Windows high contrast and voice control.
- Setup, suspension, role editing and activity search by keyboard alone. axe checked these screens,
  but nobody completed the journeys without a mouse.
- Real translations. Only English exists. Doubled text imitates longer languages.
- People with disabilities using the product.

## Before release

A person should complete the journeys in [quickstart.md](../quickstart.md) with NVDA on Windows and
TalkBack on Android, using the keyboard alone on desktop, and record the results here.
