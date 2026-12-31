# Accessibility Review: Fees

**Date**: 2026-12-31 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No known failures. SC-008 still needs a person with a screen reader and a real phone.

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | 9 screens, 12 dialogs, and fee setup while empty | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling | The same | Normal text, then every text doubled and set right to left |
| Keyboard only | Collecting a payment up to the receipt | Desktop browser, no mouse |
| Meaning without colour | Overdue, cancelled and not cleared are words | Screenshots viewed |

## Not checked

- Any screen reader, a real phone, browser zoom, high contrast or voice control.
- Setup, requests and closing the day by keyboard alone. axe checked these screens.
- A receipt on paper from a real printer.
- Real translations. Only English exists. Some words of receipts and requests are written by the server, such as
  "Returned cheque" and the amount in words, and must be included when a language is added.
- People with disabilities using the product.
