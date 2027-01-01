# Accessibility Review: Parent Portal and Online Payment

**Date**: 2027-01-01 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No known failures. SC-008 still needs a person with a screen reader and a real phone.

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | Every screen for parents, every new screen for staff and 4 dialogs, also while a payment is unfinished, checked and paid | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling of the page | The same | Normal text, then every text doubled and set right to left |
| Keyboard only | Choosing a part of the dues, paying and opening the receipt | Desktop browser, no mouse |
| Names in Indian scripts | Tamil and Hindi names on the screens | The same tests |

One problem was found and fixed: the names of three buttons for screen readers did not contain their visible text.

## Not checked

- Any screen reader, a real phone, browser zoom, high contrast or voice control.
- Razorpay's own page. Its accessibility is not in our hands.
- Report cards and receipts as PDF files with a screen reader. The same content is on a page.
- Real translations. Only English exists, which many parents may not read well. This is the most important gap for them.
- Parents using the portal on their own phones.
