# Accessibility Review: Academic Setup

**Date**: 2026-12-30 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No known failures. SC-007 still needs a person to test with a screen reader and a real
phone before release.

## What was checked

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | 8 screens, 14 dialogs, and 6 further states such as confirmations, previews and a closed year | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling | The same | Normal text, then every text doubled and set right to left |
| Keyboard only | Creating a year and making it current; adding a board, class, subjects and sections; choosing subjects | Desktop browser, no mouse |
| Appearance | Main screens and dialogs | Screenshots viewed on desktop and phone, light only |

These checks are in `e2e/tests/accessibility.spec.ts` and run with `npm --prefix e2e test`.

## Left out of the automated check

The component library keeps a hidden element that speaks button changes to screen readers. For 7
seconds it can refer to a button that is no longer on the page, which axe reports as an image without a
name. It is not visible and cannot receive focus. Listen for it in the screen reader test.

## Not checked

- Any screen reader (NVDA, TalkBack or VoiceOver).
- A real phone. Phone results come from Chromium imitating a Pixel 7, not Safari or Firefox.
- 200% and 400% browser zoom, Windows high contrast and voice control.
- Assigning teachers, combinations and preparing the next year by keyboard alone. axe checked these
  screens, but nobody completed the journeys without a mouse.
- Real translations. Only English exists. A Tamil subject name was viewed on screen.
- People with disabilities using the product.

## Before release

A person should complete the scenarios in [quickstart.md](../quickstart.md) with NVDA on Windows and
TalkBack on Android, using the keyboard alone on desktop, and record the results here.
