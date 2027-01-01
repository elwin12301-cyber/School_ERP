# Accessibility Review: Exams and Report Cards

**Date**: 2027-01-01 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No known failures. SC-008 still needs a person with a screen reader and a real phone.

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | Every exam screen, 9 dialogs, and the screens while empty, in progress and published | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling of the page | The same | Normal text, then every text doubled and set right to left. Wide tables scroll inside their own region |
| Keyboard only | Entering, saving and submitting marks. Enter and the arrows go down the column | Desktop browser, no mouse |
| Meaning without colour | States, and subjects not passed on report cards, are words. In the result sheet the low percentage itself is shown, and the result is a word | Screenshots viewed |

Two problems were found and fixed: the names of two buttons for screen readers did not contain their visible text.

## Not checked

- Any screen reader, a real phone, browser zoom, high contrast or voice control.
- Setup, publishing and corrections by keyboard alone. axe checked these screens.
- A report card on paper from a real printer. A PDF of it was viewed.
- Real translations. Only English exists. The downloaded result sheet is written in English by the server.
- People with disabilities using the product.
