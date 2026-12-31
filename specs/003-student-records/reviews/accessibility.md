# Accessibility Review: Student Records

**Date**: 2026-12-31 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No known failures. SC-008 still needs a person with a screen reader and a real phone.

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | 9 screens, 18 dialogs, restricted details and the promotion preview | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling | The same | Normal text, then every text doubled and set right to left |
| Names in Tamil, Hindi and Urdu | Lists, student page and dialogs | The same run |
| Keyboard only | Adding a student with a guardian and a place | Desktop browser, no mouse |

These checks are in `e2e/tests/accessibility.spec.ts` and `e2e/tests/students.spec.ts`.

## Not checked

- Any screen reader, a real phone, browser zoom, high contrast or voice control.
- Import, promotion, moves and transfers by keyboard alone. axe checked these screens, except the review step
  of an import.
- Real translations. Only English exists.
- People with disabilities using the product.
