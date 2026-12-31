# Accessibility Review: Student Attendance

**Date**: 2026-12-31 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No known failures. SC-008 still needs a person with a screen reader and a real phone.

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | 7 screens, 3 dialogs, and a register before marking | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling | The same. The month's table scrolls inside its own frame, which the keyboard can reach | Normal text, then every text doubled and set right to left |
| Keyboard only | Marking and saving a register | Desktop browser, no mouse |
| Meaning without colour | Statuses are words, and letters in the month | Screenshots viewed |

axe found one problem, a button whose spoken name left out its visible words. It was corrected.

## Not checked

- Any screen reader, a real phone, browser zoom, high contrast or voice control.
- School days, leave and calls by keyboard alone. axe checked these screens.
- Real translations. Only English exists.
- People with disabilities using the product.
